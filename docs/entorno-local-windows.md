# Entorno local de SGIP en Windows

Los scripts preparan el backend, la web y Expo con los manifiestos y lockfiles del repositorio. Usa un runtime externo a Git por cada copia de trabajo. PostgreSQL se ejecuta en loopback y la migración inicial se aplica a una base de desarrollo dedicada.

## Requisitos

- Windows x64 y PowerShell 7.4 o posterior. La verificación se hizo en Windows compilación 26300 y PowerShell 7.6.9. [PowerShell para Windows](https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-windows)
- Git para Windows y Node.js 24.x desde 24.3, con npm disponible en el `PATH`. La verificación usó Git 2.53.0.windows.2, Node.js 24.21.0 y npm 11.19.0. [Git](https://git-scm.com/download/win) · [Node.js](https://nodejs.org/en/download)
- El script puede descargar CPython 3.13.17 x64 de NuGet y PostgreSQL 16.16 x64 de EDB, y verifica sus sumas SHA-256. Expo SDK 58 y su CLI se instalan con el lockfile móvil de la base integrada. [CPython en Windows](https://docs.python.org/3.13/using/windows.html#the-nuget-org-packages) · [Binarios de EDB](https://www.enterprisedb.com/download-postgresql-binaries) · [Expo SDK 58](https://docs.expo.dev/versions/v58.0.0/)

## Preparación

Desde la raíz de la copia de SGIP, elige una ruta absoluta nueva fuera del repositorio. La preparación usa `backend/.venv`, `web/node_modules` y `mobile/node_modules` en esa copia, y crea `sgip_dev` con `001_ciudadanos.up.sql`. Los roles de aplicación y de QA son locales. Las contraseñas se generan en el equipo y libpq las lee desde el archivo privado del runtime.

```powershell
$runtime = Join-Path (Split-Path -Parent (Get-Location).Path) 'SGIP-runtime'
& ./scripts/entorno/Preparar-Entorno.ps1 -RuntimeRoot $runtime
```

Para reutilizar archivos oficiales previamente descargados, añade `-ArchiveCache <ruta>`. El directorio debe contener `python-3.13.17.zip` y `postgresql-16.16-2-windows-x64-binaries.zip`. Se verifica la integridad antes de usar los archivos. Los clientes siguen usando `npm ci` y el backend instala `requirements.txt`.

Si las herramientas y el clúster ya funcionan, reutilízalos. En la nueva
copia de trabajo crea un entorno virtual de Python 3.13.17, instala
`backend/requirements.txt` y ejecuta `npm ci` en `web/` y `mobile/`.
Comprueba el esquema de la base local dedicada, respáldala y aplica solo
las [migraciones pendientes 001 a 005](../backend/migrations/README.md).
El script de preparación inicial aplica la 001 en una base nueva.

## Arranque

Ejecuta cada servicio en su propia terminal PowerShell, desde la raíz del repositorio y con el mismo valor absoluto de `$runtime`. La preparación deja PostgreSQL iniciado. Tras reiniciar el equipo, arranca el clúster con `-Componente postgres`.

```powershell
& ./scripts/entorno/Ejecutar-Entorno.ps1 -RuntimeRoot $runtime -Componente postgres
& ./scripts/entorno/Ejecutar-Entorno.ps1 -RuntimeRoot $runtime -Componente api
& ./scripts/entorno/Ejecutar-Entorno.ps1 -RuntimeRoot $runtime -Componente web
& ./scripts/entorno/Ejecutar-Entorno.ps1 -RuntimeRoot $runtime -Componente movil
```

Con los puertos predeterminados, abre [FastAPI](http://127.0.0.1:8000/docs), [web](http://127.0.0.1:5173/) y [Expo web](http://localhost:8081/). El lanzador configura las URL públicas y CORS para esos procesos. Los archivos `.env.local` existentes se conservan. Para otra copia en el mismo equipo, utiliza otro runtime y pasa los mismos valores de `-PgPort`, `-ApiPort`, `-WebPort` y `-ExpoPort` a los comandos que correspondan. `Preparar-Entorno.ps1` solo necesita `-PgPort`.

Para cerrar los servicios HTTP, usa Ctrl+C en sus terminales. Detén la instancia de PostgreSQL de ese runtime con `-Componente detener-postgres`.

## Pruebas y compilación

El componente `qa` crea una base desechable y ejecuta la suite del backend. La fixture aplica y revierte la migración durante las pruebas. El script elimina la base temporal al finalizar.

```powershell
& ./scripts/entorno/Ejecutar-Entorno.ps1 -RuntimeRoot $runtime -Componente qa
& ./backend/.venv/Scripts/python.exe -B scripts/tests/test_entrega.py
& ./backend/.venv/Scripts/python.exe -B scripts/tests/test_qa_rf001_respuestas.py

npm.cmd --prefix web run lint
$env:VITE_API_URL = 'https://api.sgip.example'
npm.cmd --prefix web run build
Remove-Item Env:VITE_API_URL

Push-Location mobile
npm.cmd run lint
& .\node_modules\.bin\tsc.cmd --noEmit
node --test tests/*.test.mjs
& .\node_modules\.bin\expo.cmd install --check
npx --yes expo-doctor
$env:EXPO_PUBLIC_API_URL = 'https://api.sgip.example'
& .\node_modules\.bin\expo.cmd export --platform android --max-workers 2 --output-dir (Join-Path $runtime 'expo-android')
& .\node_modules\.bin\expo.cmd export --platform web --max-workers 2 --output-dir (Join-Path $runtime 'expo-web')
Remove-Item Env:EXPO_PUBLIC_API_URL
Pop-Location
```

Usa esas URL de ejemplo en una terminal dedicada para verificar las compilaciones. Un despliegue requiere la URL HTTPS real de su API.

Con los cuatro servicios iniciados, el chequeo opcional de navegador registra una cuenta ficticia por cliente, confirma la respuesta visible y comprueba duplicados y validación. Requiere Microsoft Edge y Playwright Core en el runtime.

```powershell
$qaBrowser = Join-Path $runtime 'qa-navegador'
New-Item -ItemType Directory -Path $qaBrowser -Force | Out-Null
npm.cmd --prefix $qaBrowser install --no-save --ignore-scripts --no-audit --no-fund playwright-core@1.65.1
node ./scripts/entorno/verificar-registro.mjs $runtime 8000 5173 8081
```

El resultado se escribe en `registro-resultados.json` en el runtime. Las cuentas generadas permanecen en la base local de desarrollo. Usa una copia y un runtime de prueba si quieres una base sin esos registros.

## Verificaciones posteriores

- **Reportes en dispositivo.** Usa Expo Go compatible con SDK 58, una API HTTPS y datos ficticios. Consulta la evidencia transferida de macOS e iPhone y los casos físicos pendientes en la [traza de reportes](../.trace/SGIP-REPORTES.md).
- **Supabase Storage.** Introduce `SUPABASE_URL` y `SUPABASE_SECRET_KEY` directamente en el archivo local `backend/.env` y conserva `SUPABASE_STORAGE_BUCKET=sgip-evidencias`. Comprueba la exclusión con `git check-ignore -- backend/.env`. La configuración se carga solo al proceso del backend. Para las pruebas de reportes, inicia Uvicorn y Vite con TLS de prueba vigente y configura la URL de la API por HTTPS en ambos clientes. [Supabase Storage](https://supabase.com/docs/guides/storage)
- **Gemini.** La prueba autenticada con datos ficticios corresponde a la etapa de su integración. [Claves de Gemini](https://ai.google.dev/gemini-api/docs/api-key)
- **Dependencias.** Los hallazgos, alcance de exposición y propuestas selectivas se registran en la [evaluación de compatibilidad y dependencias](compatibilidad-entorno-local.md).
