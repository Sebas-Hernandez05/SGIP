# SGIP-DOCKER-01 — PostgreSQL nativo para desarrollo y QA

Fecha 29/11/2026. Rama local `entrega/retiro-docker`, desde `develop` en
`7ef296c71d18fc6fee5da31fedb1ba085c7635b6`.

## Fuentes y alcance

- [Proyecto SGIP](https://app.notion.com/p/3de14e04c5cb8030af75c0a1fcb134e1), versión observada del 09/11/2026. La API central es el punto de acceso a datos desde web y móvil.
- [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e) y [Casos de Uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8), versiones observadas del 15/10/2026. RF-001 y CU-01 sirven de referencia para la suite de registro.
- [Modelos y Diagramas](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a), versión observada del 09/11/2026, sección 5.3. PostgreSQL es la base del modelo lógico.
- [Seguridad y Base del Sistema](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5), seguimiento del 29/11/2026. Registra 22 pruebas de RF-001 en la base de integración con Python 3.12.14 y PostgreSQL 16.16 desechable.
- [Atlas de interfaces](../ref/SGIP-Mockups.html) en el SHA base. Contiene 12 pantallas web y 10 móviles. El formulario de demostración difiere del [contrato ratificado RF-001](../docs/contrato-rf-001.md) en los campos de registro.

El cambio documenta la ejecución local y las pruebas con PostgreSQL nativo.
`DATABASE_URL` conecta la API a la base de desarrollo migrada y
`TEST_DATABASE_URL` apunta a una base de QA vacía, dedicada y temporal. La
fixture aplica y revierte la migración `001` durante la suite. La guía usa el
archivo privado de contraseñas de libpq para evitar secretos en las URI y el
historial de comandos.

## Trabajo y evidencia

| Tarea | Responsable y dependencia | Verificación |
| --- | --- | --- |
| DB-01. Documentar arranque y QA nativos | `base_datos`, a partir de `backend/tests/test_registration.py` y el contrato de entorno | En PowerShell 7.6.9, `Parser::ParseInput` aceptó los cuatro bloques. Con `createdb`, `pytest` y `dropdb` simulados, pasaron los escenarios de éxito, fallo de pytest con limpieza y fallo de creación sin llamada a `dropdb`. |
| INT-01. Actualizar los puntos de entrada y auditar referencias | Coordinación, sobre las ramas remotas leídas desde la copia local y después de DB-01 | `git ls-tree` y `git grep` sobre las nueve puntas remotas no encontraron archivos de configuración ni automatizaciones de contenedores. Se reemplazó la instrucción histórica de reproducción por un enlace al procedimiento nativo. `git diff --check`, código 0. |
| QA-01. Revisar la entrega integrada y ejecutar regresiones disponibles | `calidad` y coordinación, sobre INT-01 | Enlaces y bloques PowerShell validados. La simulación independiente cubrió los tres escenarios de DB-01 y un fallo de `dropdb` informado. En Windows, Python 3.14.0 y Node 24.21.0: `python -B scripts/tests/test_entrega.py`, 6 aprobadas, `node --test mobile/tests/registration.test.mjs`, 4 aprobadas, y `python -B scripts/tests/test_qa_rf001_respuestas.py`, 5 aprobadas con acceso local a loopback. Los tres comandos terminaron con código 0. |
| QA-02. Ejecutar la guía con PostgreSQL real | `calidad`, cierre de la instrucción 01.1 | PostgreSQL 16.16 nativo y Python 3.13.17. `python -m pytest -q` terminó con código 0, 22 pruebas aprobadas, cero omitidas y un aviso de deprecación de Starlette/AnyIO. Se comprobó la migración inicial en una segunda base temporal. Las dos bases se eliminaron. |

### Evidencia de cierre de QA-02

La primera revisión carecía de PostgreSQL nativo y de un entorno reutilizable
del backend. El intento histórico de `python -B -m pytest -q` terminó con
código 1 al faltar `pytest`. La evidencia anterior en Notion corresponde
al SHA base.

El 29/11/2026 se ejecutó el [procedimiento de QA](../backend/README.md#pruebas-con-postgresql-nativo)
desde `backend/` con PowerShell 7.6.9, el clúster local PostgreSQL 16.16 en
`127.0.0.1:55432`, el rol `sgip_qa` y `PGPASSFILE` externo al repositorio.
`createdb --template=template0` creó una base vacía con nombre único y
`TEST_DATABASE_URL` apuntó a esa base. La suite terminó con
`22 passed, 1 warning in 3.50s` y estado 0. Incluyó los casos de
persistencia, auditoría, reversión, duplicados concurrentes y restricciones.
`dropdb` retiró la base de QA y se limpió `TEST_DATABASE_URL`.

En una segunda base temporal exclusiva, `psql -X -w -v ON_ERROR_STOP=1
--dbname $env:DATABASE_URL -f migrations/001_ciudadanos.up.sql` terminó con
código 0 y registró `BEGIN`, dos `CREATE TABLE` y `COMMIT`. Una consulta
confirmó la versión PostgreSQL 16.16 y las tablas `ciudadanos` y
`auditoria_ciudadanos`. La base temporal se eliminó con `dropdb`. Ambas
comprobaciones se limitaron a loopback y a las bases creadas para QA-02.

El lockfile móvil conserva `is-docker` como detector transitivo de las
herramientas de desarrollo de React Native. El entorno local y las pruebas no
requieren el motor. Las menciones restantes en los resultados de QA anteriores
describen las ejecuciones originales.

QA-02 queda verificada. La entrega conserva su aprobación independiente de
acuerdo con `AGENTS.md`.
