# Instrucción 05.1 · Windows y traspaso de reportes

29/11/2026. Rama local `entrega/entorno-windows-051` desde
`origin/develop` en `265326d380610de36ba6cc0f152af8d139657a70`.
La copia de trabajo de esta entrega es independiente de los worktrees
anteriores. Los cambios locales existentes se conservaron.

[Instrucción 05](SGIP-REPORTES.md) · [Entorno Windows](../docs/entorno-local-windows.md) ·
[PR #12 de reportes](https://github.com/Sebas-Hernandez05/SGIP/pull/12) ·
[PR #13 de Expo SDK 58](https://github.com/Sebas-Hernandez05/SGIP/pull/13)

## Preparación comprobada

- Windows x64, Python 3.13.17, Node.js 24.21.0, npm 11.19.0 y PostgreSQL 16.16 nativo. Se reutilizaron las herramientas instaladas.
- Entorno virtual del backend creado con Python 3.13.17. `pip install -r requirements.txt` y `pip check` terminaron con código 0. Incluye `python-multipart==0.0.20`.
- `npm ci` terminó con código 0 en web y móvil. Expo quedó en 58.1.0 y React Native en 0.88.1, según el lockfile integrado.
- `sgip_dev` se confirmó en el clúster local de PostgreSQL en loopback. La migración 001 ya existía. Se guardó un respaldo local en formato custom, se verificó con `pg_restore --list` y se aplicaron 002–005. Las filas preexistentes de cuentas y auditoría coincidieron antes y después.
- `git check-ignore -- backend/.env` confirmó la exclusión del archivo. Al proceso del backend corresponde leer `SUPABASE_URL`, `SUPABASE_SECRET_KEY` y `SUPABASE_STORAGE_BUCKET=sgip-evidencias` desde ese archivo local.

## Evidencias Windows

| Comprobación | Resultado |
| --- | --- |
| Backend | `python -B -m pytest -q -p no:cacheprovider` con PostgreSQL 16.16. 53 aprobadas, 0 omitidas, un aviso de deprecación de Starlette y AnyIO. Base desechable eliminada. Las pruebas de descarga y permisos de reportes usaron Storage simulado. |
| Scripts | `python -B scripts/tests/test_entrega.py` y `python -B scripts/tests/test_qa_rf001_respuestas.py`. 6 y 5 aprobadas, respectivamente. |
| Web | `npm run lint` y `npm run build`, ambos código 0. |
| Móvil | `npm run lint`, `tsc --noEmit` y `node --test tests/*.test.mjs`, todos código 0. 14 pruebas aprobadas, 0 omitidas. `expo install --check` aprobó la compatibilidad y Expo Doctor obtuvo 20/20. |
| Servicios y prueba básica | FastAPI y Vite devolvieron HTTP 200 sobre HTTPS con una CA temporal nueva que se verificó desde el cliente. Edge comprobó inicio de sesión `201` y consulta de reportes `200`. La API comprobó restauración, alta, detalle y consulta del reporte ficticio con transporte web y nativo. Se retiraron los datos de prueba de esta ejecución. Expo Metro sirvió el manifiesto de iOS para SDK 58 y el bundle de desarrollo, ambos HTTP 200. |
| Supabase real desde Windows | El 29/11/2026, `verificar-storage.py` en el runtime local terminó con código 0. La consulta autenticada de metadatos devolvió `200` y confirmó que `sgip-evidencias` es privado. FastAPI creó un reporte con imagen PNG ficticia (`201`) y devolvió una copia con los mismos bytes al propietario (`200`). La descarga sin sesión devolvió `401`, la de otra cuenta `403` y la URL pública de Storage denegó el acceso (`400`). |
| Limpieza y credenciales | Se eliminó únicamente el objeto de prueba de Supabase y se confirmó su ausencia. También se retiraron el reporte y sus filas dependientes, las dos cuentas ficticias y sus sesiones y registros de alta. Git ignora `backend/.env`. Una búsqueda por coincidencia exacta en el índice y 34 commits alcanzables terminó sin coincidencias de la URL o el secreto, sin imprimir sus valores. |

Las pruebas usaron FastAPI en `https://127.0.0.1:18443`, Vite en
`https://127.0.0.1:15443` y Metro en el puerto `18086` de loopback.
El certificado temporal, la clave privada, el respaldo y los archivos
de validación están en el runtime local fuera de Git. La prueba de
navegador fijó la clave pública del certificado temporal para esa sesión.

## Dependencias y pendientes

`npm audit --package-lock-only --json` devolvió tres alertas moderadas
y cero altas o críticas. Las tres entradas describen una sola cadena
`expo` → `@expo/fingerprint` → `minimatch` 10.2.6
([GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249)).
La dependencia afectada participa en la herramienta de compilación de Node.
Se conserva SDK 58 con el lockfile aprobado.

La [traza de reportes](SGIP-REPORTES.md) conserva por separado la evidencia
transferida de macOS e iPhone, CI y Windows. La denegación de permisos y
selección desde galería quedan pendientes de QA físico. D15, UIM-10 y las
decisiones de parametrización conservan su estado. CU-06 y CU-23 se
conciliarán en las entregas de IA y duplicados.
