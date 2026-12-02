# Despliegue de producción de SGIP

Preparación web/API del 02/12/2026 en `entrega/despliegue-web-api`, desde la base
aprobada de la instrucción 13.1, `9704b42b8a2ddbbba9d2b09e9e3e3f8050cfb740`.
`develop` se verificó en `8891bc6750b5420bf644d02c8f02a82e20f4faa9`.
El alcance móvil vigente es exclusivamente **Android**. Las exportaciones de
otras plataformas que aparecen en evidencias anteriores son antecedentes de QA.

## Estado comprobado

| Componente | Resultado observado | Pendiente para aceptación |
| --- | --- | --- |
| Render | Conector disponible, con respuesta `USER_NOT_LOGGED_IN` | Conexión de cuenta, workspace, publicación del código aprobado y despliegue real |
| Supabase | Proyecto `SGIP`, `vtzjaofdvbjmvcfjwyud`, `ACTIVE_HEALTHY`, PostgreSQL 17.12, organización en plan `free` | 001–012 aplicadas, 35 tablas con RLS y acceso público revocado. Pendiente conexión TLS de aplicación |
| Storage | Bucket `sgip-evidencias` existente con `public=false` | Carga y descarga autenticadas desde la API desplegada y denegación a terceros |
| Gemini | Integración implementada en el backend | Clave privada de proyecto sin facturación y prueba real del modelo configurado |
| Evaluador | CLI y workflow preparados para intervalo de 300 segundos | Credencial de rol mínimo, certificado CA, workflow publicado y ejecución real |
| Android | Compilación y D15 a cargo de la instrucción 13.2.1 en otro directorio | APK firmada, integración de la verificación nativa y pruebas físicas finales |

Los resultados locales y las comprobaciones mediante conectores se registran en
`.trace/DESPLIEGUE-WEB-API.md`. Una respuesta de salud acredita disponibilidad del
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
3. Cargar las variables privadas y el certificado público de la CA. Configurar
   `ALLOWED_WEB_ORIGIN` y `CORS_ORIGINS` con el origen HTTPS exacto asignado por Render.
4. Desplegar el SHA aprobado. Verificar build, procesos, HTTPS, salud, HTML,
   recursos estáticos y rutas de navegación. Registrar URL, deploy ID y SHA.
5. Ejecutar la matriz funcional de producción con cuentas ficticias por rol.
   Conservar registros y trazas de fallos sin cuerpos, claves, tokens ni cookies.

## Configuración privada

| Variable o archivo | Destino | Condición |
| --- | --- | --- |
| `APP_ENV=production` | Render y evaluador | Obligatorio |
| `DATABASE_URL` | Render | Rol privado del backend, conexión Session Pooler `5432` o directa, `sslmode=verify-full` |
| `PGSSLROOTCERT` | Render | Ruta al certificado CA oficial obtenido del proyecto Supabase, por ejemplo `/etc/secrets/supabase-ca.crt` |
| `CORS_ORIGINS`, `ALLOWED_WEB_ORIGIN` | Render | Origen HTTPS exacto de la web |
| `SGIP_WEB_CANAL_SECRET` | Render | Secreto aleatorio dedicado de al menos 32 bytes, compartido solo por BFF y API |
| `SUPABASE_URL` | Render | URL HTTPS del proyecto |
| `SUPABASE_SECRET_KEY` | Render | Clave privada del backend, acceso al bucket autorizado |
| `SUPABASE_STORAGE_BUCKET` | Render | `sgip-evidencias`, privado |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Render | Clave de nivel gratuito y modelo disponible |
| `PROD_DATABASE_URL` | GitHub Actions secret | Rol exclusivo del evaluador con `sslmode=verify-full` |
| `PROD_DATABASE_CA` | GitHub Actions secret | Certificado CA PEM del proyecto |
| `SGIP_PROD_CRON_ENABLED` | GitHub Actions variable | `true` únicamente tras verificar las dependencias |

El certificado CA se obtiene en Database Settings del proyecto y se suministra al
cliente PostgreSQL. Registrar la prueba de cifrado y validación de certificado y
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

## Pruebas finales al recibir la APK Android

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

El proyecto conserva cinco objetos preexistentes del bucket privado. Los roles `sgip_api`
y `sgip_cron` se crearon sin contraseña y requieren aprovisionamiento privado antes
de usarlos desde Render o GitHub Actions. El conector administrativo permite comprobar
los grants y las denegaciones de `anon` y `authenticated`; su usuario no puede hacer
`SET ROLE sgip_api` o `sgip_cron`. Las pruebas con esos roles se realizaron localmente.

La aceptación de producción requiere las pruebas reales pendientes. La huella
intermedia identifica la preparación revisable y sus limitaciones.
