# Migraciones de PostgreSQL de SGIP

`001_ciudadanos.up.sql` es la primera versión del esquema. Se aplica una sola vez
en una base PostgreSQL vacía. No modifica tablas preexistentes con otros nombres. No usa
`IF NOT EXISTS`: una instalación incompatible falla y revierte la transacción.

Configura `DATABASE_URL` en el entorno del backend y aplica con un cliente
PostgreSQL autorizado (sin escribir contraseñas en el historial):

```powershell
$env:PGDATABASE = $env:DATABASE_URL
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/001_ciudadanos.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/002_sesiones_usuario.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/003_gestion_cuentas.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/004_parametrizacion.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/005_reportes.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/006_duplicados.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/007_clasificacion_ia.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/008_ordenes_trabajo.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/009_operacion_cuadrillas.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/010_seguimiento_comunicaciones.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/011_indicadores_vencimientos.up.sql
```

En una base con `001` aplicada, ejecuta las migraciones pendientes en orden
tras verificar el respaldo. `002` amplía los roles permitidos y añade sesiones
opacas, preservando las filas de ciudadanos y su auditoría. La API pública
sigue asignando el rol ciudadano por defecto. Las cuentas QA con otros roles
se crean en la base desechable de pruebas.

`003` añade `auditoria_cuentas` para registrar el actor, la cuenta, la
operación y la fecha en altas, ediciones, activaciones y desactivaciones
administrativas. También admite `desactivada` como motivo de revocación
de sesión. Conserva las cuentas, sesiones y eventos de registro anteriores.
Aplica `003_gestion_cuentas.down.sql` antes de revertir `002`. Si existen
eventos administrativos o sesiones revocadas por desactivación, la reversión
de `003` se detiene y preserva el historial. Para volver a una versión
anterior en ese caso, sigue un plan de recuperación aprobado.

`006` crea el registro de candidatos de duplicidad y recupera coincidencias
de reportes ya clasificados. Aplica RN-01 con la fecha de creación y conserva
ambos reportes y sus evidencias. Los candidatos quedan pendientes de revisión.
Aplica `006_duplicados.down.sql` antes de revertir `005`. La reversión retira
los candidatos pendientes y se detiene si existen decisiones o su historial.
La reaplicación vuelve a detectar coincidencias vigentes. Para revertir tras
una decisión, utiliza un respaldo validado y un plan de recuperación aprobado.

`011` añade índices parciales y compuestos (`idx_ordenes_vencimiento` e `idx_reporte_historial_operacion_fecha`) para acelerar las consultas de indicadores, tiempos de atención y detección de vencimientos sin duplicar tablas existentes. Su reversión (`011_indicadores_vencimientos.down.sql`) elimina únicamente esos índices de forma segura.

`010` crea el buzón interno con destinatarios individuales y publica las
transiciones nuevas dentro de la transacción que registra el historial. El
cierre explícito genera un único aviso de cierre. Se conserva el historial
anterior sin avisos retroactivos. Añade solicitudes de información y sus
respuestas, una valoración por ciudadano propietario y reporte, y el registro
de solicitudes y decisiones de reapertura con una pendiente por reporte.
Aplica `010_seguimiento_comunicaciones.down.sql` antes de revertir `009`.
Si existen avisos, datos de seguimiento o sus eventos, la reversión se detiene
y los preserva. Para volver a una versión anterior en ese caso, usa un plan de
recuperación aprobado.

La reversión `002_sesiones_usuario.down.sql` elimina las sesiones y restaura
la restricción de roles de `001`. Si existen cuentas con roles distintos de
ciudadano, el SQL falla dentro de la transacción y preserva los datos. En ese
caso se debe resolver la vuelta de versión con un plan de recuperación
aprobado para esas cuentas.

El backend utiliza psycopg 3. La restricción única del correo normalizado resuelve
también registros concurrentes; la creación del ciudadano y de su auditoría
ocurren dentro de la misma transacción. Los clientes no acceden a esta base.
La auditoría solo conserva identificadores, operación y fecha, nunca contraseñas.
Los identificadores se generan con UUID en el backend. Los tiempos son
`TIMESTAMPTZ`; su representación UTC se normaliza al consultar desde la API.

Antes de actualizar una base con datos, genera una copia de seguridad con
`pg_dump` según la operación del entorno y valida su restauración en una base de
prueba. La reversión `001_ciudadanos.down.sql` elimina ambas tablas y sus datos:
úsala únicamente en una base de prueba desechable o con un respaldo validado.
Para recuperar datos en un entorno real, restaura el respaldo; no ejecutes la
reversión como sustituto de una restauración.

La aceptación requiere probar instalación vacía, unicidad ante concurrencia,
restricciones, rollback si falla auditoría, reversión y reaplicación en PostgreSQL
real. La revisión de SQL o un repositorio simulado no sustituyen esas pruebas.
