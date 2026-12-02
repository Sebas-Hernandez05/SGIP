# Instrucción 10 · Seguimiento, comunicaciones, validación y reapertura

Fecha de inicio: 1 de diciembre de 2026. Rama local `entrega/seguimiento-comunicaciones` desde `develop` en `d843ec314c43b6768113a93d1e00ec3e441b7d5b` (PR #18). La rama remota `develop` coincidió al iniciar.

## Fuentes y decisiones

- RF-048 comunica al propietario las transiciones existentes y CU-16 define su recepción. RF-053 y CU-15 conservan el detalle con historial, comentarios y evidencias protegidos. [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e) · [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8)
- El catálogo de requerimientos prevalece sobre el desplazamiento de números RF recogido en 5.1 y las fichas de CU. Se conservan los identificadores de los CU y el modelo de destinatarios individuales. [Modelo 5.3 y pantallas 5.4](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a) · [Modelo entidad-relación](../ref/SGIP_Diagrama_ER_Corregido.html) · [Mockups](../ref/SGIP-Mockups.html)
- RF-052 y CU-18. En esta conversación el responsable ratificó solicitud motivada del propietario con el reporte cerrado, una solicitud pendiente, y decisión motivada de funcionario web. La aprobación devuelve el reporte a clasificado. Se conservan órdenes, actividades, evidencias y cualquier historial previo. La clasificación manual y la IA no permiten eludir la reapertura.
- RF-049, RF-050 y RF-051 quedaron ratificados el 01/12/2026 en la conversación de la entrega y en el bloque existente de Notion. RF-049 autoriza la solicitud de texto obligatorio por funcionario y una respuesta por el propietario. Ambas acciones producen historial y conservan el estado. RF-050 autoriza el cierre explícito desde resuelto al verificar la atención y el estado terminal de las órdenes. RF-051 autoriza una valoración única del propietario, con dos resultados y comentario optativo, en un reporte cerrado. Las valoraciones por ciclo quedan aplazadas. [Contrato de implementación](../docs/contrato-seguimiento-comunicaciones.md) · [Seguimiento del proyecto](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5)
- La clasificación genérica no verificaba la atención y finalizar una orden solo actualizaba la orden. Se incorporó la resolución explícita de clasificado a resuelto. El cierre es una confirmación posterior. Las dos operaciones comprueban primero las órdenes y registran por separado el actor y la verificación. La comprobación admite reportes atendidos sin órdenes.

## Implementación

- Base de datos. Migración reversible 010 con avisos y destinatarios, solicitudes de reapertura e información y validaciones ciudadanas. La respuesta y la valoración se vinculan por clave foránea al propietario del reporte. La reversión se protege ante datos persistidos de la entrega.
- API central. Permisos por propiedad y canal, bloqueos transaccionales por reporte, deduplicación e historial. El buzón registra entregas y lecturas individuales. El cierre entrega un único aviso específico. La clasificación y la creación de órdenes respetan los estados resuelto y cerrado.
- Web. UIW-12 ofrece consulta, filtro, lectura, paginación y vínculo al detalle. El ciudadano puede responder, valorar y pedir reapertura. El funcionario puede solicitar información, comprobar resolución y cierre por separado y decidir una reapertura.
- Móvil. UIM-08 incorpora listado, filtro, lectura, actualización y enlace. El detalle permite responder, valorar, solicitar reapertura y consultar el historial y las evidencias.
- Responsables. Especialistas de datos, API y web en rutas disjuntas. Coordinación realizó el cliente móvil, las pruebas, la integración y el seguimiento.

## Verificación previa de RF-048, RF-052 y RF-053

| Comprobación | Evidencia |
| --- | --- |
| PostgreSQL 16.16, Python 3.13.17 | Migraciones 001–010 en base desechable. La reversión de 010 preserva reportes previos y se bloquea ante notificaciones o reaperturas persistidas. Pasaron 86 pruebas, incluida privacidad, lectura independiente, concurrencia, reapertura idempotente y conservación de una orden finalizada, su actividad y su evidencia. Se reprodujo la advertencia existente de Starlette TestClient. |
| Scripts y web | 11 pruebas de scripts aprobadas. Lint y compilación web correctos. |
| Expo SDK 58 | 14 pruebas móviles aprobadas. Pasaron TypeScript, lint sin avisos, comprobación en línea de dependencias de Expo y exportación iOS. |
| Microsoft Edge | En la API y PostgreSQL desechables, el ciudadano leyó el aviso, siguió su enlace al detalle, consultó el historial y solicitó reapertura con motivo. El funcionario aprobó en Edge y se observó el estado clasificado con el evento de aprobación. El reporte de prueba partió cerrado como dato de preparación. |
| iPhone físico | Expo Go SDK 58 en iPhone físico por HTTPS y LAN. El propietario leyó el aviso, abrió REP-QA-I10-002 y solicitó reapertura. El funcionario aprobó el mismo reporte en Edge. PostgreSQL confirmó clasificado, APROBADA, el historial de solicitud/aprobación y dos avisos leídos. Se detuvieron los servicios de la prueba y se eliminó la base desechable. |

Las comprobaciones físicas anteriores se reutilizan para la lectura independiente y la reapertura. [Seguimiento del proyecto](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5)

## Verificación de la versión con RF-049, RF-050 y RF-051

| Comprobación | Evidencia | Resultado |
| --- | --- | --- |
| Regresión completa de backend | `Ejecutar-SGIP-local.ps1 -Componente qa`, PostgreSQL 16.16 desechable y Python 3.13.17. 92 pruebas en 190,09 s, incluida la migración 001–010, reversión vacía y protección ante datos persistidos. El primer ensayo de 010 detectó una colisión en el nombre de dos restricciones. Se corrigió el nombre y la regresión pasó completa. Permanece una advertencia de obsolescencia de Starlette TestClient. La base de regresión se eliminó. | Código 0 |
| Pruebas específicas de la instrucción | `python -B -m pytest -q tests/test_seguimiento_comunicaciones.py tests/test_informacion_validacion.py tests/test_cierre_seguimiento.py`. 9 pruebas en 37,17 s en una segunda base desechable, eliminada al terminar. | Código 0 |
| RF-049 | `test_informacion_validacion.py`. Verifica texto obligatorio, permisos de solicitud y respuesta, aislamiento por reporte, aviso al propietario, dos respuestas simultáneas, reintento exacto, historial y estado conservado. | Aprobado |
| RF-050 | `test_cierre_seguimiento.py`. Verifica permiso de funcionario web, confirmación de atención, estados habilitantes, órdenes pendientes o terminales, aviso de cierre único, historial y carrera entre crear una orden y resolver. Finalizar la orden conserva el reporte clasificado. | Aprobado |
| RF-051 | `test_informacion_validacion.py`. Verifica propietario, reporte cerrado, valoración insatisfactoria, comentario recortado, respuesta idempotente, estado cerrado y valoración persistente tras reabrir y volver a cerrar. | Aprobado |
| Scripts | `python -B -m pytest -q scripts`. 11 pruebas. | Código 0 |
| Web | `npm run lint` y `npm run build`. | Código 0 |
| Móvil | `npm run lint`, `tsc --noEmit`, `node --test` con 14 pruebas, `expo install --check` y exportación de iOS con Expo SDK 58. | Código 0 |
| Demostración complementaria | El 02/12/2026 en Microsoft Edge y en un iPhone físico con Expo Go SDK 58 por HTTPS se verificó el flujo de REP-QA-I10-003. El funcionario envió la solicitud, vio la respuesta registrada desde el iPhone, confirmó la resolución y después confirmó el cierre. El propietario leyó el aviso de cierre y guardó una valoración satisfactoria sin comentario. Edge mostró la valoración y el reporte siguió cerrado. | Aprobado |

### Evidencia de PostgreSQL para REP-QA-I10-003

Antes de borrar la base de demostración se consultaron las tablas de reportes, solicitudes, historial, avisos, destinatarios, sesiones, órdenes y valoraciones. Se confirmó una solicitud respondida, una valoración satisfactoria sin comentario, una orden conservada en `finalizada` y tres avisos leídos por el propietario. El aviso de cierre era de tipo `CIERRE` y apareció una vez. Las sesiones correspondieron al funcionario web y al propietario móvil.

| Operación | Actor | Estado anterior | Estado nuevo |
| --- | --- | --- | --- |
| `informacion_solicitada` | Funcionario web | clasificado | clasificado |
| `informacion_respondida` | Ciudadano propietario en iPhone | clasificado | clasificado |
| `resolucion_confirmada` | Funcionario web, verificación registrada | clasificado | resuelto |
| `reporte_cerrado` | Funcionario web, verificación registrada | resuelto | cerrado |
| `validacion_ciudadana` | Ciudadano propietario en iPhone | cerrado | cerrado |

El historial mostró además un comentario general de QA ingresado mientras Expo Go aún usaba el paquete anterior de SGIP. Se recargó el paquete desde Metro y se comprobó la respuesta en el formulario de seguimiento. La consola web detectó una clave de React duplicada entre los dos paneles del detalle. Se corrigió la clave y se volvió a abrir ese mismo reporte en Edge. Ambos paneles, la valoración y el historial se mostraron sin repetir la advertencia. Lint y compilación web volvieron a pasar. El ajuste se limitó a la identidad del panel en React. La API, las migraciones y el cliente móvil conservan la versión probada.

Se cerró la sesión web temporal, se detuvieron Vite, Metro y las dos API de la demostración, y se eliminaron la base desechable, los scripts y la exportación temporal de iOS de esta comprobación. La consulta de solo lectura confirmó que `sgip_dev` carece de las tablas de la migración 010 comprobadas. Se conserva la configuración HTTPS compartida de QA. Los resultados se registraron en el bloque existente de Notion. [Seguimiento del proyecto](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5)

## Archivos de la entrega

- `.trace/SGIP-SEGUIMIENTO-COMUNICACIONES.md`
- [`backend/app/controllers/notificaciones.py`](../backend/app/controllers/notificaciones.py)
- [`backend/app/controllers/reaperturas.py`](../backend/app/controllers/reaperturas.py)
- [`backend/app/controllers/seguimiento.py`](../backend/app/controllers/seguimiento.py)
- [`backend/app/main.py`](../backend/app/main.py)
- [`backend/app/repositories/ia.py`](../backend/app/repositories/ia.py)
- [`backend/app/repositories/notificaciones.py`](../backend/app/repositories/notificaciones.py)
- [`backend/app/repositories/ordenes.py`](../backend/app/repositories/ordenes.py)
- [`backend/app/repositories/reaperturas.py`](../backend/app/repositories/reaperturas.py)
- [`backend/app/repositories/reportes.py`](../backend/app/repositories/reportes.py)
- [`backend/app/repositories/seguimiento.py`](../backend/app/repositories/seguimiento.py)
- [`backend/app/repositories/sessions.py`](../backend/app/repositories/sessions.py)
- [`backend/app/schemas/notificaciones.py`](../backend/app/schemas/notificaciones.py)
- [`backend/app/schemas/reaperturas.py`](../backend/app/schemas/reaperturas.py)
- [`backend/app/schemas/seguimiento.py`](../backend/app/schemas/seguimiento.py)
- [`backend/app/services/notificaciones.py`](../backend/app/services/notificaciones.py)
- [`backend/app/services/ordenes.py`](../backend/app/services/ordenes.py)
- [`backend/app/services/reaperturas.py`](../backend/app/services/reaperturas.py)
- [`backend/app/services/seguimiento.py`](../backend/app/services/seguimiento.py)
- [`backend/migrations/010_seguimiento_comunicaciones.down.sql`](../backend/migrations/010_seguimiento_comunicaciones.down.sql)
- [`backend/migrations/010_seguimiento_comunicaciones.up.sql`](../backend/migrations/010_seguimiento_comunicaciones.up.sql)
- [`backend/migrations/README.md`](../backend/migrations/README.md)
- [`backend/tests/test_seguimiento_comunicaciones.py`](../backend/tests/test_seguimiento_comunicaciones.py)
- [`backend/tests/test_cierre_seguimiento.py`](../backend/tests/test_cierre_seguimiento.py)
- [`backend/tests/test_informacion_validacion.py`](../backend/tests/test_informacion_validacion.py)
- [`docs/contrato-seguimiento-comunicaciones.md`](../docs/contrato-seguimiento-comunicaciones.md)
- [`mobile/src/app/ingresar.tsx`](../mobile/src/app/ingresar.tsx)
- [`mobile/src/app/notificaciones.tsx`](../mobile/src/app/notificaciones.tsx)
- [`mobile/src/app/ordenes.tsx`](../mobile/src/app/ordenes.tsx)
- [`mobile/src/app/reportes.tsx`](../mobile/src/app/reportes.tsx)
- [`mobile/src/components/reaperturas-reporte.tsx`](../mobile/src/components/reaperturas-reporte.tsx)
- [`mobile/src/components/seguimiento-reporte.tsx`](../mobile/src/components/seguimiento-reporte.tsx)
- [`mobile/src/services/api.ts`](../mobile/src/services/api.ts)
- [`mobile/src/services/report-session.ts`](../mobile/src/services/report-session.ts)
- [`mobile/src/services/reportes.ts`](../mobile/src/services/reportes.ts)
- [`mobile/src/services/seguimiento.ts`](../mobile/src/services/seguimiento.ts)
- [`web/src/App.tsx`](../web/src/App.tsx)
- [`web/src/Login.tsx`](../web/src/Login.tsx)
- [`web/src/Notificaciones.css`](../web/src/Notificaciones.css)
- [`web/src/Notificaciones.tsx`](../web/src/Notificaciones.tsx)
- [`web/src/Ordenes.tsx`](../web/src/Ordenes.tsx)
- [`web/src/ReportFollowupPanel.tsx`](../web/src/ReportFollowupPanel.tsx)
- [`web/src/ReportReopeningPanel.tsx`](../web/src/ReportReopeningPanel.tsx)
- [`web/src/Reportes.css`](../web/src/Reportes.css)
- [`web/src/Reportes.tsx`](../web/src/Reportes.tsx)
- [`web/src/notificacionesApi.ts`](../web/src/notificacionesApi.ts)
- [`web/src/reportesApi.ts`](../web/src/reportesApi.ts)
