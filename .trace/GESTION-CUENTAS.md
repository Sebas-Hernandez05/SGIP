# Gestión de cuentas · RF-003, RF-004, RF-005 y RF-016 a RF-018

29/11/2026. Rama local `entrega/gestion-cuentas-cierre`. Base `develop`
`e9b939daebd73618dac14ec045b99d5d2829b2ad`, con
[RF-002 integrado](https://github.com/Sebas-Hernandez05/SGIP/pull/6).
Se aplicó el parche de revisión de gestión de cuentas al nuevo worktree.
Se cotejó su contenido con la versión probada originalmente y se repitieron
las verificaciones sobre esta base. La rama de trabajo previa se conservó.

## Fuentes y decisiones

- [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e), revisión 15/10/2026. Permisos por rol, auditoría de fecha, usuario y operación, acceso del administrador y gestión de cuentas.
- [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8), revisión 15/10/2026. CU-20 delimita las cuentas de funcionarios y ciudadanos. CU-08 describe el dominio operativo de cuadrillas. Los RF específicos rigen el alcance de cuentas solicitado.
- [Modelos y Diagramas](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a), edición observada 09/11/2026. Se aplica UIW-10 junto al [mockup HTML](../ref/SGIP-Mockups.html). UIM-10 queda pendiente.
- [Seguridad y Base del Sistema](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5), edición observada 29/11/2026. D15 limita el canal del administrador a web en RF-002. T22–T24 cubren gestión, estado y rol.

El responsable confirmó el 29/11/2026 que la entrega incluye administración
web, rol fijo en el alta y permisos versionados. Esto concilia el alcance de
T24 con CU-20 y deja RF-005 móvil pendiente. La cuenta de cuadrilla mantiene
su rol y su autenticación móvil según RF-002. Las asociaciones, capacidades
y áreas de la entidad cuadrilla siguen el alcance operativo de CU-08.

## Implementación coordinada

| Tarea | Responsable | Resultado |
| --- | --- | --- |
| GC-00 | Coordinación | [Contrato de cuentas](../docs/contrato-gestion-cuentas.md), base y decisiones ratificadas. |
| GC-01 | Base de datos | Migración 003, preservación de identidad, auditoría de cuentas y revocación por desactivación. |
| GC-02/03 | Backend | Permisos comprobados con una sesión web administrativa vigente, administración de cuentas y transacciones auditadas. |
| GC-04 | Frontend web | UIW-10 para listar, crear, editar y cambiar estado. |
| GC-05 | Calidad y coordinación | Regresión, PostgreSQL desechable, permisos y navegador contra la API real. |

## Evidencias repetidas sobre develop con RF-002 integrado

| Criterio | Comando, entorno y resultado |
| --- | --- |
| Regresión RF-001/RF-002 y cuentas | `python -B -m pytest -q -p no:cacheprovider` en Windows, Python 3.13.17 y PostgreSQL 16.16 nativo. Ejecución independiente de calidad, código 0: 44 aprobadas, 0 omitidas (22 RF-001, 16 RF-002 y 6 de cuentas), en 30,37 s. Un aviso de deprecación de Starlette/AnyIO. |
| Permisos y sesiones | La suite comprobó falta de sesión, roles no administrativos, canal y origen, sesión sustituida y administrador inactivo. Verificó desactivación, rechazo de la sesión revocada, reactivación con un ingreso nuevo y auditoría de los cambios. Una prueba concurrente aislada obtuvo `401` al revocar la sesión de un administrador mientras esperaba el bloqueo, con la cuenta objetivo y la auditoría intactas. La comprobación CORS permitió `PATCH` desde el origen configurado y rechazó el encabezado privado QA y el origen ajeno. |
| Migración y reversión | `psql -v ON_ERROR_STOP=1` en bases desechables. Instalación 001–003, actualización desde 002, conservación de cuentas y auditorías previas, reversión y reaplicación antes de usar 003. Reversión rechazada con SQLSTATE 55000 ante historial de cuentas o revocaciones por desactivación, con datos conservados. |
| Recuperación y atomicidad | `pg_dump` y `pg_restore`, código 0. Cuatro tablas restauradas con filas idénticas y restricciones verificadas. Una prueba provocó el fallo de la inserción de auditoría y confirmó que el cambio de estado y la revocación se revirtieron juntos. |
| Web | `npm run lint` y `npm run build`, código 0. Edge, Vite, FastAPI y PostgreSQL en loopback confirmaron alta, edición, desactivación, reactivación, revocación y accesos `401` y `403`. La base confirmó cuatro eventos con actor y fecha y la revocación por desactivación. La prueba presentó la credencial QA desde el ejecutor, fuera del frontend. La prueba de interfaz en Edge verificó foco, teclado, cancelación, paginación, estado vacío, error de red, `503`, reintento y retirada de los datos tras `401`. La tabla mantuvo el desplazamiento dentro del contenedor a 390 px en la prueba integrada. |
| Regresión móvil | `npm run lint`, `tsc --noEmit` y `node --test tests/*.test.mjs`, todos código 0, 11 pruebas. El backend verificó el ciclo de acceso y revocación de cuadrilla con el transporte nativo. La entrega de gestión carece de cambios en el código móvil. |

Se usaron datos ficticios y bases desechables. Los scripts de comprobación
del navegador, las capturas y los resultados detallados están en la
carpeta de validación local fuera del repositorio. No se guardan claves
de QA ni contraseñas de uso manual en la entrega.

## Estado de entrega

El canal operativo de administrador sigue pendiente bajo D15.
RF-005 móvil queda pendiente según la confirmación del responsable.
La entrega se prepara sobre el SHA de `develop` que integra RF-002.
El commit y la publicación quedan pendientes de la aceptación explícita
de la huella oficial generada con `scripts/entrega.py preparar`.
