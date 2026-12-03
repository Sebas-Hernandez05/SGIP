# Despliegue de producción de SGIP

Preparación web/API del 02/12/2026 en `entrega/despliegue-web-api`, desde la base
aprobada de la instrucción 13.1, `9704b42b8a2ddbbba9d2b09e9e3e3f8050cfb740`.
`develop` se verificó en `8891bc6750b5420bf644d02c8f02a82e20f4faa9`.
El alcance móvil vigente es exclusivamente **Android**. Las exportaciones de
otras plataformas que aparecen en evidencias anteriores son antecedentes de QA.

## Estado comprobado

| Componente | Resultado observado | Pendiente para aceptación |
| --- | --- | --- |
| Render | Cuenta autorizada, `My Workspace`, servicio `sgip-web-api` Free, web y salud HTTPS operativas sobre `e3d1db4` | CA del nuevo árbol y validación funcional real; credenciales dedicadas cargadas |
| Supabase | Proyecto `SGIP`, `vtzjaofdvbjmvcfjwyud`, `ACTIVE_HEALTHY`, PostgreSQL 17.12, organización en plan `free` | 001–012 aplicadas, 35 tablas con RLS y acceso público revocado. Pendiente conexión TLS de aplicación |
| Storage | Bucket `sgip-evidencias` existente con `public=false` | Proveedor real verificado desde cliente backend local; falta flujo desde API desplegada |
| Gemini | Integración implementada en el backend | Cliente backend local contra proveedor gratuito verificado; falta flujo real desde Render |
| Evaluador | CLI y workflow preparados para intervalo de 300 segundos | CLI real con rol mínimo y CA aprobada; falta workflow publicado y schedule |
| Android | 13.2.1 publicada en `0c29c95`, con módulo nativo, APK firmada y migración 013 | Revisión integrada de seguridad, URL HTTPS asignada; revalidación de cadena y pruebas con API integrada |

Los resultados locales y las comprobaciones mediante conectores se registran en
`.trace/DESPLIEGUE-WEB-API.md` y `.trace/INTEGRACION-DESPLIEGUE-013.md`. Una respuesta de salud acredita disponibilidad del
proceso HTTP. Las pruebas de autenticación, persistencia, Storage e IA se ejecutan
por separado antes de declarar el sistema operativo.

## Recursos gratuitos y límites

- Render aloja un único Web Service `free`, con web, BFF y FastAPI. El servicio se
  suspende tras 15 minutos sin tráfico y comparte las 750 horas gratuitas mensuales
  del workspace con otros servicios gratuitos. Verificar consumo existente antes
  de crearlo. El primer acceso tras suspensión puede tener demora. El sistema de
  archivos es efímero. [Render Free](https://render.com/docs/free)
- Supabase mantiene PostgreSQL y Storage en su organización gratuita. Verificar
  cuotas y uso antes de importar datos. Conservar el bucket privado y todas las
  operaciones de datos y Storage detrás de la API central. [Precios Supabase](https://supabase.com/pricing)
- Gemini usa una clave de un proyecto con nivel gratuito y sin facturación
  habilitada para este despliegue. Comprobar disponibilidad y cuota del modelo
  configurado antes de probar. Un 429/503 conserva la clasificación manual y deja
  trazabilidad del intento. [Precios Gemini](https://ai.google.dev/gemini-api/docs/pricing)
- GitHub Actions programa el evaluador cada cinco minutos. Las ejecuciones pueden
  retrasarse y el workflow programado opera desde la rama predeterminada. Verificar
  esa rama y las condiciones de gratuidad del repositorio antes de habilitarlo.
  [Eventos programados](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

## Web, BFF y API en Render

`render.yaml` define un servicio nativo Python que compila Vite con Node y ejecuta
el supervisor de `scripts/iniciar_render.py`. El supervisor inicia Uvicorn en
loopback y `web/server.mjs` en el puerto público asignado por Render. Las señales
de parada y la salida inesperada de un proceso detienen ambos componentes.

La web consume `/api/v1` en el mismo origen. El BFF conserva el contrato HMAC
aprobado para web, las cookies `__Host-sgip_session`, la validación de origen y el
saneamiento de cabeceras externas. El transporte móvil queda sujeto a la
verificación nativa que integra el otro agente. No activar un atajo QA en producción.

Procedimiento para la publicación aprobada:

1. Revisar diff, evidencia y huella. Publicar la rama únicamente tras aceptación
   explícita de esa huella, siguiendo `AGENTS.md` y `scripts/entrega.py`.
2. Seleccionar el workspace confirmado de Render. Revisar los servicios existentes
   y las horas disponibles. Crear o actualizar exclusivamente el servicio SGIP con
   `plan: free`, rama `entrega/despliegue-web-api` y despliegue automático desactivado.
3. Cargar las variables privadas y usar la CA pública versionada. Configurar
   `ALLOWED_WEB_ORIGIN` y `CORS_ORIGINS` con el origen HTTPS exacto asignado por Render.
4. Desplegar el SHA aprobado. Verificar build, procesos, HTTPS, salud, HTML,
   recursos estáticos y rutas de navegación. Registrar URL, deploy ID y SHA.
5. Ejecutar la matriz funcional de producción con cuentas ficticias por rol.
   Conservar registros y trazas de fallos sin cuerpos, claves, tokens ni cookies.

URL de producción asignada y verificada con certificado TLS y hostname:
https://sgip-web-api.onrender.com. Servicio `srv-dc89daijnfac73e7mar0`, workspace
confirmado `tea-dc894o6k1f9s73817na0`, región Oregon. El autor de 13.2.1 debe usar
este origen HTTPS para la integración final de su APK.

La consola pública y la salud responden 200. Se comprobó 401 sin sesión y 403
ante origen ajeno. Estas verificaciones todavía no acreditan el inicio de sesión
con PostgreSQL, las fotografías o Gemini. El servicio tiene deploy automático
apagado y sigue en el SHA aprobado e3d1db4 mientras se revisa la integración nueva.

## Configuración privada

| Variable o archivo | Destino | Condición |
| --- | --- | --- |
| `APP_ENV=production` | Render y evaluador | Obligatorio |
| `DATABASE_URL` | Render | Rol privado del backend, conexión Session Pooler `5432` o directa, `sslmode=verify-full` |
| `PGSSLROOTCERT` | Render | `backend/certificates/supabase-ca-2021.crt`, CA pública oficial resuelta por el supervisor |
| `CORS_ORIGINS`, `ALLOWED_WEB_ORIGIN` | Render | Origen HTTPS exacto de la web |
| `SGIP_WEB_CANAL_SECRET` | Render | Secreto aleatorio dedicado de al menos 32 bytes, compartido solo por BFF y API |
| `SUPABASE_URL` | Render | URL HTTPS del proyecto |
| `SUPABASE_SECRET_KEY` | Render | Clave privada del backend, acceso al bucket autorizado |
| `SUPABASE_STORAGE_BUCKET` | Render | `sgip-evidencias`, privado |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Render | Clave de nivel gratuito y modelo disponible |
| `PROD_DATABASE_URL` | GitHub Actions secret | Rol exclusivo del evaluador con `sslmode=verify-full` |
| `SGIP_PROD_CRON_ENABLED` | GitHub Actions variable | `true` únicamente tras verificar las dependencias |

La CA pública oficial se obtuvo del enlace de Database Settings, se incorporó al
repositorio y se verificó por SHA-256 DER
`807025ad50d4ed219d2c9c7d299c004f824eb00cf7f65afef607d07b72e6cafa`.
El supervisor resuelve su ruta antes de iniciar la API y Actions usa el mismo archivo.
El certificado público permite verificar el servidor; las claves privadas siguen
en los almacenes privados correspondientes. Registrar la prueba de cifrado y validación de certificado y
hostname. Una consulta a `pg_stat_ssl` por el conector administrativo o por el pooler
no acredita por sí sola el enlace entre Render y Supabase.
[Conexión PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres)

Las claves existentes del equipo se conservan. Si hace falta una credencial dedicada,
coordinar su creación con el titular y cargarla en el almacén privado correspondiente.
La rotación o revocación de credenciales compartidas requiere autorización separada.

## PostgreSQL y Storage

1. Inventariar esquema, historial de migraciones, bucket y objetos existentes.
   En una base con datos, obtener y verificar un respaldo antes de cambiar esquema.
2. En el proyecto vacío identificado, aplicar las migraciones aprobadas `001` a
   `012` por orden. Registrar cada versión en `esquema_migraciones` dentro de la
   misma transacción que el esquema y conservar el historial del proveedor.
3. Para conexiones directas usar `python scripts/migrar_bd.py --production` con
   configuración privada y CA. Usar Session mode para mantener los bloqueos de
   sesión del migrador. Una base con esquema previo sin tracking requiere
   comparación y baseline revisados antes de ejecutar el migrador.
4. Aplicar el endurecimiento de `docs/sql/seguridad-supabase.sql`. Verificar que
   las tablas de negocio carezcan de acceso `anon`/`authenticated` por Data API.
   El cliente web y Android acceden a los datos exclusivamente por FastAPI.
5. Aprovisionar el rol de aplicación y el rol de evaluador con acceso mínimo.
   Cargar sus credenciales por canal privado. Comprobar restricciones y accesos
   negativos con ambos roles.
6. Comprobar que `sgip-evidencias` sigue privado. El backend debe permitir JPG,
   PNG y WEBP según los contratos aprobados. Probar carga, descarga, tamaño máximo,
   acceso del propietario y denegación sin sesión o desde otra cuenta. Registrar
   los identificadores ficticios creados y acordar su limpieza posterior.

## Evaluador de vencimientos

La CLI `python -m app.jobs.evaluar_vencimientos` comparte las reglas y la
idempotencia del servicio de indicadores. El workflow toma la conexión del rol
mínimo y exige `verify-full` con CA. Comprobar los permisos exactos con el SQL de
`docs/sql/rol-evaluador.sql` antes de habilitar el secreto.

Primero ejecutar manualmente la CLI del árbol aprobado con conexión privada del
rol mínimo y CA, y revisar su salida, las notificaciones y una segunda ejecución
sin duplicados. GitHub exige que el archivo con `workflow_dispatch` exista en la
rama predeterminada para poder lanzarlo. Después de la integración aprobada,
verificar ese prerrequisito, ejecutar el workflow manual y habilitar el schedule. Registrar al menos dos ejecuciones programadas con sus
horas reales, duración y resultado. La suspensión de Render debe permitir que el
job siga ejecutándose en GitHub Actions. RNF-08 conserva su medición pendiente.

## Pruebas reales de web y API

Con datos ficticios, registrar esperado, observado, URL y SHA por caso:

- HTTPS, cookie Secure/HttpOnly/SameSite y rechazo de origen ajeno o firma falsa.
- Registro ciudadano, correo duplicado, inicio, consulta y cierre de sesión,
  sustitución de sesión anterior, inactividad y desactivación de cuenta.
- Funcionario y administrador por web, denegación de operaciones por rol y
  pertenencia, conservación de sesión ante un intento de canal no autorizado.
- Parametrización, reporte con fotografía privada, clasificación manual y
  propuesta real de Gemini pendiente de revisión humana. Verificar aceptación,
  modificación y rechazo por funcionario y el manejo de cuota/fallo del proveedor.
- Órdenes, estados, reglas de asignación, historial, comunicaciones, cierre,
  valoración, reapertura e indicadores. Las acciones exclusivas de cuadrilla
  Android se completarán con la APK y su canal verificado.
- Evaluador manual y programado, alertas a funcionarios e idempotencia.
- Reinicio del servicio, persistencia de PostgreSQL/Storage, arranque en frío y
  tiempos medidos en las condiciones documentadas.

## Integración de 13.2.1 y migración 013

El commit `0c29c95071f05fadc2a94ebee0e36bba59796393` incorpora la autenticación
Android mediante Key Attestation y prueba de posesión, la migración 013 y el módulo
nativo `com.sgip.pereira.movil`. La evidencia del autor registra aceptación física
en Moto Edge 60 Fusion, Android 17. El artefacto firmado pertenece a esa entrega.
Esta rama incorpora su código y ejecuta regresiones de backend y web.

La migración 013 crea desafíos, dispositivos y nonces de solicitudes, y agrega una
FK nullable a sesiones. Su aplicación de producción requiere respaldo recuperable
y verificación de datos 001–012, además de RLS y grants de las tres tablas nuevas
antes del commit. El rol del evaluador conserva sus permisos actuales.

`SGIP_ANDROID_PACKAGE` y `SGIP_ANDROID_SIGNER_SHA256` deben coincidir exactamente
con el paquete y certificado del APK aprobado. El origen HTTPS asignado ya se comunicó al responsable. El autor de 13.2.1 debe
confirmar el origen embebido y revalidar su APK y cadena real frente a la API
integrada cuando se publique el siguiente SHA aprobado.

La revisión integrada del verificador añade validación de ruta X.509 con PyCA,
restricciones CA, usos de clave, vigencias y profundidad, además del rechazo de
caché de revocación vencida. Se conserva el contrato de desafío, registro y PoP.
La clave vinculada a PoP debe corresponder a la primera extensión de atestación
confiable desde la raíz. Se requiere repetir la validación con la cadena real del
Moto y la APK existente antes de aprobar el canal Android en este despliegue.
[Verificación Android](https://developer.android.com/privacy-and-security/security-key-attestation)

## Pruebas finales con la APK Android

1. Registrar SHA-256 de APK, versión, package name, digest de firma, dispositivo y
   versión Android. Instalar el artefacto aprobado por el responsable de 13.2.1.
2. Verificar que los orígenes públicos coinciden con Render y que el módulo nativo
   satisface el contrato D15 ratificado. Probar nonce usado, vencido, alterado,
   aplicación/firma no autorizadas y dispositivo revocado con el otro agente.
3. Verificar login ciudadano y cuadrilla, expiración/cierre, almacenamiento seguro
   y denegación de funcionario/administrador desde Android conforme a permisos.
4. Crear reporte Android y consultarlo en web. Asignar una orden desde web,
   aceptarla/iniciarla/pausarla/reanudarla/finalizarla desde Android y comprobar
   persistencia e historial en web.
5. Capturar evidencia física antes/durante/después, probar permisos denegados y
   selección de galería. Interrumpir la red en un envío y reintentar con la misma
   `Idempotency-Key`, comprobando un único objeto y registro.
6. Probar buzón, respuesta a seguimiento, aviso de cierre, valoración y reapertura
   desde la cuenta propietaria. Verificar denegación al cambiar de cuenta.
7. Comprobar teclado, lector de pantalla, carga, error y recuperación de red en el
   dispositivo soportado. Conservar los pendientes de aceptación física previos
   hasta contar con evidencia específica.

El proyecto conserva cinco objetos preexistentes del bucket privado y un PNG nuevo de QA documentado. Los roles `sgip_api`
y `sgip_cron` recibieron credenciales dedicadas mediante SCRAM después de comprobar
que todavía carecían de contraseña. La conexión de API ya está guardada en Render.
Las credenciales se conservan en el almacenamiento privado local con permisos 0600. El conector administrativo permite comprobar
los grants y las denegaciones de `anon` y `authenticated`; su usuario no puede hacer
`SET ROLE sgip_api` o `sgip_cron`. Las pruebas con esos roles se realizaron localmente.

La aceptación de producción requiere las pruebas reales pendientes. La huella
intermedia identifica la preparación revisable y sus limitaciones.
