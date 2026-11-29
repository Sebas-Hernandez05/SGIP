# API central de SGIP

RF-001 cubre el registro ciudadano para UIW-01 y UIM-01. El alta termina sin
abrir sesión. RF-002 cubre el ingreso y cierre de sesión en la API central.
Consulta el [contrato de autenticación](../docs/contrato-rf-002.md).
La administración web de cuentas usa `/api/v1/administracion/cuentas`.
El [contrato de gestión de cuentas](../docs/contrato-gestion-cuentas.md)
describe los permisos, las operaciones y su auditoría.

## Entorno local

Usa una instancia local de PostgreSQL nativo en `127.0.0.1` (PostgreSQL 16 es
la referencia de pruebas). Verifica que `psql`, `createdb` y `dropdb` estén
disponibles en `PATH` y usa un rol local de desarrollo con permiso `CREATEDB`.
Ejecuta los comandos en PowerShell desde `backend/` con Python 3.12 o 3.13.
Comprueba la versión con `python --version` antes de crear el entorno. Si
usas una instalación portátil, invoca su `python.exe` por ruta absoluta.
Abre una terminal dedicada para cada procedimiento.

Si PostgreSQL exige contraseña, configura el [archivo de contraseñas de
libpq](https://www.postgresql.org/docs/16/libpq-pgpass.html) en
`%APPDATA%\postgresql\pgpass.conf` o usa `PGPASSFILE` para indicar otro archivo
privado fuera del repositorio. La entrada debe cubrir `127.0.0.1`, el puerto,
el rol local, la base de mantenimiento `postgres` y las bases del procedimiento.
El campo de base puede ser `*` para el rol local dedicado de un servidor local.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Crea `sgip_dev` una vez en una instancia de desarrollo y aplica las
[migraciones en orden](migrations/README.md) (`001`, `002` y `003`) antes de
iniciar la API. Ajusta el puerto y el nombre del rol a los valores de tu
instancia. Usa únicamente una base de pruebas con datos ficticios. Las
dependencias directas están fijadas; el entorno local no modifica paquetes
globales.

```powershell
$sgipPgPort = 5432
$sgipPgRole = 'sgip_local'
$sgipUriRole = [uri]::EscapeDataString($sgipPgRole)
$env:DATABASE_URL = "postgresql://${sgipUriRole}@127.0.0.1:${sgipPgPort}/sgip_dev"

createdb -h 127.0.0.1 -p $sgipPgPort -U $sgipPgRole -w --maintenance-db=postgres --template=template0 sgip_dev
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear sgip_dev.' }
psql -X -w -v ON_ERROR_STOP=1 --dbname $env:DATABASE_URL -f migrations/001_ciudadanos.up.sql
if ($LASTEXITCODE -ne 0) { throw 'No se pudo aplicar la migración 001.' }
psql -X -w -v ON_ERROR_STOP=1 --dbname $env:DATABASE_URL -f migrations/002_sesiones_usuario.up.sql
if ($LASTEXITCODE -ne 0) { throw 'No se pudo aplicar la migración 002.' }
psql -X -w -v ON_ERROR_STOP=1 --dbname $env:DATABASE_URL -f migrations/003_gestion_cuentas.up.sql
if ($LASTEXITCODE -ne 0) { throw 'No se pudo aplicar la migración 003.' }
```

Para volver a iniciar la API, configura `DATABASE_URL` con la base de desarrollo
ya migrada y ejecuta:

```powershell
$env:CORS_ORIGINS = 'http://localhost:5173'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Contrato de registro

POST /api/v1/ciudadanos, JSON con nombre, correo, contrasena.
Nombre recortado de 2 a 120 caracteres, correo válido recortado y en minúsculas
(máximo 254), contraseña de 12 a 128 caracteres conservada exactamente como
se recibe. Estas longitudes son decisiones de implementación, no reglas
explícitas en Notion. No se aceptan campos adicionales, incluidos rol y estado.

201 devuelve id UUID, nombre, correo, rol: ciudadano, estado: activo
 y fecha_registro UTC. Nunca devuelve credenciales ni hash. 409 devuelve
{ "detail": "El correo ya está registrado." }; 422 devuelve una lista detail
con loc, type, msg, sin valores enviados; 503 devuelve
{ "detail": "El servicio no está disponible. Intenta más tarde." }.
La unicidad la impone PostgreSQL para cubrir solicitudes concurrentes. La
cuenta y la auditoría se crean en una transacción. Las contraseñas se derivan
mediante scrypt (N=32768, r=8, p=1, sal aleatoria de 16 bytes, clave de 64 bytes).

## Producción y seguridad

Configurar APP_ENV=production, DATABASE_URL con TLS y CORS_ORIGINS con
orígenes HTTPS explícitos separados por comas. Sin configuración CORS no se
habilitan orígenes de navegador. La API redirige HTTP a HTTPS en producción;
el proxy inverso debe terminar TLS y aceptar tráfico externo únicamente por
HTTPS. Configurar Uvicorn --proxy-headers --forwarded-allow-ips exclusivamente
con las IP del proxy confiable (nunca * en una red abierta).

No guardar .env, URLs con credenciales ni datos reales en Git. Desactivar
captura de cuerpos y datos sensibles en logs del proxy y del despliegue. El
endpoint público no admite elegir privilegios. La respuesta de duplicado es
explícita para el formulario; agregar controles de abuso/rate limiting en el
despliegue antes de abrirlo a tráfico público. La conformidad HTTPS y las
latencias reales se verifican en el entorno desplegado.

## Pruebas con PostgreSQL nativo

Desde `backend/`, ejecuta la suite en una base vacía y desechable con
`TEST_DATABASE_URL`. Las fixtures aplican las migraciones necesarias y limpian
el esquema. Las claves de canal de las pruebas se establecen en la fixture y
corresponden solo a datos ficticios. Si la variable falta, pytest omite las
pruebas que requieren la base.

```powershell
$sgipPgPort = 5432
$sgipPgRole = 'sgip_local'
$sgipUriRole = [uri]::EscapeDataString($sgipPgRole)
$sgipQaDb = 'sgip_qa_' + [guid]::NewGuid().ToString('N')
$sgipPgOptions = @('-h', '127.0.0.1', '-p', $sgipPgPort, '-U', $sgipPgRole, '-w', '--maintenance-db=postgres')

createdb @sgipPgOptions --template=template0 $sgipQaDb
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear la base de pruebas.' }

try {
    $env:TEST_DATABASE_URL = "postgresql://${sgipUriRole}@127.0.0.1:${sgipPgPort}/${sgipQaDb}"
    .\.venv\Scripts\python.exe -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'La suite de backend falló.' }
} finally {
    Remove-Item Env:TEST_DATABASE_URL -ErrorAction SilentlyContinue
    dropdb @sgipPgOptions $sgipQaDb
    if ($LASTEXITCODE -ne 0) { throw "No se pudo eliminar la base temporal $sgipQaDb." }
}
```

`/openapi.json` documenta la API. La suite comprueba que generar dos hashes de
una misma contraseña produce valores distintos y que el hash difiere del
texto plano. El manejo de errores sigue la [documentación de
FastAPI](https://fastapi.tiangolo.com/tutorial/handling-errors/).

El flujo ciudadano web usa un origen autorizado en `CORS_ORIGINS`. En
desarrollo de navegador, usar el mismo hostname para Vite o Expo web y la
API, por ejemplo `127.0.0.1` en ambos, para conservar el mismo sitio a
través de puertos distintos. El cliente nativo usa SecureStore. La
validación del canal para roles restringidos está limitada al entorno de QA.
