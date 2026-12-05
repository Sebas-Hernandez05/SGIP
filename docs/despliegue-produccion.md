# Despliegue de producción de SGIP

Preparación web/API del 02/12/2026 en `entrega/despliegue-web-api`, desde la base
aprobada de la instrucción 13.1, `9704b42b8a2ddbbba9d2b09e9e3e3f8050cfb740`.
`develop` se verificó en `8891bc6750b5420bf644d02c8f02a82e20f4faa9`.
El alcance móvil vigente es exclusivamente **Android**. Las exportaciones de
otras plataformas que aparecen en evidencias anteriores son antecedentes de QA.

## Estado comprobado

| Componente | Resultado observado | Pendiente para aceptación |
| --- | --- | --- |
| Render | Web/BFF y API HTTPS en el único servicio Free, deploy `4baebb6`, automático desactivado | Desplegar únicamente el SHA de publicación aprobado |
| Supabase | Migraciones `001`–`013`, RLS en 38 tablas públicas y conexión `verify-full` con CA oficial | Limpieza autorizada y conservando auditoría |
| Storage | Bucket privado `sgip-evidencias`, acceso autorizado y denegación pública comprobados | Clave anterior revocada y clave dedicada verificada |
| Gemini | Modelo configurado, recomendación real y revisión humana verificadas | Clave anterior revocada y clave dedicada verificada |
| Evaluador | CLI manual con rol mínimo, CA oficial y segunda ejecución sin duplicados | Integrar workflow y verificar ejecuciones programadas |
| Android | PA-03 y PA-04 en Moto Edge 60 Fusion por Wi-Fi con APK firmada y D15 | Aprobación de distribución de la APK |

La [aceptación física](../.trace/ACEPTACION-PRODUCCION-13.3.2.md) y la [integración del despliegue](../.trace/INTEGRACION-DESPLIEGUE-013.md) distinguen las comprobaciones locales de las realizadas en producción.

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
saneamiento de cabeceras externas. El BFF conserva los encabezados firmados de Android para que FastAPI valide la atestación y la prueba de posesión.

Procedimiento para la publicación aprobada:

1. Revisar diff, evidencia y huella. Publicar la rama únicamente tras aceptación
   explícita de esa huella, siguiendo `AGENTS.md` y `scripts/entrega.py`.
2. Seleccionar el workspace confirmado de Render. Revisar los servicios existentes
   y las horas disponibles. Usar el servicio SGIP existente con `plan: free`. Mantener el despliegue automático desactivado y seleccionar la revisión aprobada para publicación.
3. Cargar las variables privadas y usar la CA pública versionada. Configurar
   `ALLOWED_WEB_ORIGIN` y `CORS_ORIGINS` con el origen HTTPS exacto asignado por Render.
4. Desplegar el SHA aprobado. Verificar build, procesos, HTTPS, salud, HTML,
   recursos estáticos y rutas de navegación. Registrar URL, deploy ID y SHA.
5. Ejecutar la matriz funcional de producción con cuentas ficticias por rol.
   Conservar registros y trazas de fallos sin cuerpos, claves, tokens ni cookies.

La [URL de producción](https://sgip-web-api.onrender.com/) se conserva. El servicio `srv-dc89daijnfac73e7mar0` sirve actualmente `4baebb6` en la región Oregon. Web y salud responden HTTP 200. El próximo despliegue debe registrar el SHA efectivo y mantener la URL de la APK.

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

Las dos claves antiguas se retiraron de Windows 051 y de sus proveedores con autorización explícita. Las comprobaciones posteriores confirmaron Render, el bucket privado y una generación ficticia con Gemini. Mantener las credenciales dedicadas en los almacenes privados correspondientes.

## PostgreSQL y Storage

1. Inventariar esquema, historial de migraciones, bucket y objetos existentes.
   En una base con datos, obtener y verificar un respaldo antes de cambiar esquema.
2. En el proyecto vacío identificado, aplicar las migraciones aprobadas `001` a
   `013` por orden. En producción consultar primero el historial y aplicar solo las pendientes. Registrar cada versión en `esquema_migraciones` dentro de la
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
verificar ese prerrequisito, habilitar `SGIP_PROD_CRON_ENABLED=true` en una ventana aprobada y probar el despacho manual. Registrar al menos dos ejecuciones programadas con sus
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
  Android se verificaron con la APK y su canal atestado durante PA-04.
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
con el paquete y certificado del APK aprobado. La APK aceptada contiene el origen HTTPS de Render. El paquete, el digest de firma y la cadena TEE se comprobaron en 13.3.2.

La revisión integrada del verificador añade validación de ruta X.509 con PyCA,
restricciones CA, usos de clave, vigencias y profundidad, además del rechazo de
caché de revocación vencida. Se conserva el contrato de desafío, registro y PoP.
La clave vinculada a PoP debe corresponder a la primera extensión de atestación
confiable desde la raíz. La cadena real del Moto se verificó con la misma APK durante 13.3.2.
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

## Operación y recuperación

- Antes de cambiar un esquema en producción, tomar un respaldo privado de PostgreSQL y registrar el inventario de Storage. Restaurar el respaldo primero en una base desechable. Comprobar versiones de migración, conteos, relaciones, RLS y privilegios con los roles de aplicación y evaluador.
- Si falla un despliegue, mantener el servicio Free y la URL de producción. Consultar el deploy anterior y la compatibilidad de su código con el esquema aplicado. Ejecutar el rollback autorizado solo después de comprobar compatibilidad. Verificar salud, autenticación, D15, Storage y Gemini, y registrar el SHA activo.
- Si el esquema requiere recuperación, conservar un respaldo del estado afectado. Validar el procedimiento en una copia, la consistencia de los objetos privados y el acceso por rol antes de intervenir sobre producción.
- Conservar catálogos y auditoría durante la limpieza de aceptación. Tras aprobar los IDs y las dependencias, usar los mecanismos de SGIP para desactivar las cuentas ficticias de ciudadano, funcionario y cuadrilla y revocar sus sesiones. Para la cuenta administradora de arranque, coordinar un procedimiento auditado separado y confirmar primero un administrador operativo. Los borrados de registros y objetos privados requieren alcance y respaldo por separado.
