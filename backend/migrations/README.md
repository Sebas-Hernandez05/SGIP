# Migraciones de registro y sesiones

`001_ciudadanos.up.sql` es la primera versión del esquema. Se aplica una sola vez
en una base PostgreSQL vacía. No modifica tablas preexistentes con otros nombres. No usa
`IF NOT EXISTS`: una instalación incompatible falla y revierte la transacción.

Configura `DATABASE_URL` en el entorno del backend y aplica con un cliente
PostgreSQL autorizado (sin escribir contraseñas en el historial):

```powershell
$env:PGDATABASE = $env:DATABASE_URL
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/001_ciudadanos.up.sql
psql -X -v ON_ERROR_STOP=1 -f backend/migrations/002_sesiones_usuario.up.sql
```

En una base con `001` aplicada, ejecutar solo `002_sesiones_usuario.up.sql`
tras verificar el respaldo. `002` amplía los roles permitidos y añade sesiones
opacas, preservando las filas de ciudadanos y su auditoría. La API pública
sigue asignando el rol ciudadano por defecto. Las cuentas QA con otros roles
se crean en la base desechable de pruebas.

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
