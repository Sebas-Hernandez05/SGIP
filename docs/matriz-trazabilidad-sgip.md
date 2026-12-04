# Matriz de trazabilidad integral · SGIP (Instrucción 12.1)

Auditoría integral sobre `develop` (`1a5c99c3adecd463f0f2b667c0075fd647b99645`) y `entrega/integracion-final` (`cd37c4de4bd5a5f25407b1616f0eb55094eaa39e`).
Estados: **aprobado** (implementación + evidencia verificable), **parcial** (implementado con limitación/pendiente acotado), **pendiente** (requiere decisión, medición en despliegue o aceptación física 12.2), **no aplicable** (con justificación).

> **Estado de avance:** **instrucciones 12.1–12.3, 13.2.1, 13.2.2 y aceptación física 13.3.2 completadas** sobre [Requerimientos Específicos en Notion](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e), alcance oficial **Web + Android (APK propio firmado)** (`iOS` excluido de `v1.0.0`), BFF web HTTPS y atestación nativa Android (`TEE`) verificados en producción (`https://sgip-web-api.onrender.com`) con Moto Edge 60 Fusion por Wi-Fi (`4baebb6`). `RNF-08` continúa **pendiente** y `RNF-09` **parcial**.
> **Conciliación de referencias históricas:** el antiguo `RF-037` sobre límites de la IA fue reubicado en la sección 3.3 como `RR-01` (desplazando `RF-038`–`RF-067` a `RF-037`–`RF-066` en la renumeración histórica, consolidándose la sección 3.1 vigente en `RF-001`–`RF-059`). Notion usa `CU-25` para trazabilidad y también para alertas de plazos en la ficha detallada. El diagrama y el listado por actor identifican alertas como `CU-26`. Se conserva la nomenclatura de origen y se traza la prestación por `RF-058` y `RF-059`.

## 1. Requerimientos Funcionales (`RF-001` a `RF-059`)

| ID | Descripción (Notion 3.1) | Componente | Implementación principal | Evidencia verificable | Estado | Pendientes / Notas |
| --- | --- | --- | --- | --- | --- | --- |
| RF-001 | Registro del ciudadano | Backend, Web, Móvil | `controllers/citizens.py`, `web/src/App.tsx`, `mobile/src/app/index.tsx`, `001_ciudadanos` | `test_registration.py`, `web`/`mobile` tests, Edge | **aprobado** | — |
| RF-002 | Controlar la autenticación de los usuarios | Backend, Web, Móvil | `controllers/sessions.py`, `web/src/Login.tsx`, `mobile/src/app/ingresar.tsx`, `002_sesiones_usuario`, `013_atestacion_movil` | `test_sessions.py`, móvil `session.ts` tests, Edge BFF HTTPS y APK `com.sgip.pereira.movil` en Moto Edge 60 Fusion contra Render prod (`13.3.2`) | **aprobado** | Alcance Web + Android (`v1.0.0`); `iOS` excluido. |
| RF-003 | Controlar el acceso según permisos del rol | Backend | `services/sessions.py`, `repositories/sessions.py` | `test_sessions.py`, `test_accounts.py`, todos los routers | **aprobado** | — |
| RF-004 | Registrar fecha, usuario y operación | Backend, BD | `auditoria_ciudadanos`, `auditoria_cuentas`, `auditoria_parametrizacion`, `reporte_historial`, `historial_orden` | Pruebas de rollback y auditoría por módulo | **aprobado** | — |
| RF-005 | Permitir al administrador acceder por web o móvil | Backend, Web | Web: `Accounts.tsx`, `Parametrizacion.tsx`, `Indicadores.tsx` | `test_accounts.py`, `test_parametrizacion.py` | **aprobado** | Ratificado excluir `UIM-10` móvil en esta versión; acceso administrativo completo en Web. |
| RF-006 | Crear categorías de reportes urbanos | Backend, Web | `POST /api/v1/parametrizacion/categorias`, `Parametrizacion.tsx`, `004` | `test_parametrizacion.py` | **aprobado** | — |
| RF-007 | Modificar categorías de reportes urbanos | Backend, Web | `PATCH /api/v1/parametrizacion/categorias/{id}`, `Parametrizacion.tsx` | `test_parametrizacion.py` | **aprobado** | — |
| RF-008 | Consultar categorías de reportes urbanos | Backend, Web | `GET /api/v1/parametrizacion/categorias` | `test_parametrizacion.py` | **aprobado** | — |
| RF-009 | Activar/desactivar categorías de reportes urbanos | Backend, Web | `PATCH /api/v1/parametrizacion/categorias/{id}/estado` | `test_parametrizacion.py` | **aprobado** | — |
| RF-010 | Establecer prioridades de atención | Backend, Web | `prioridades` en `parametrizacion.py`, `Parametrizacion.tsx` | `test_parametrizacion.py` | **aprobado** | D07 (límites/plazos por prioridad) pendiente de ratificación. |
| RF-011 | Crear zonas de atención | Backend, Web | `POST /api/v1/parametrizacion/zonas` | `test_parametrizacion.py` | **aprobado** | — |
| RF-012 | Modificar zonas de atención | Backend, Web | `PATCH /api/v1/parametrizacion/zonas/{id}` | `test_parametrizacion.py` | **aprobado** | — |
| RF-013 | Activar/desactivar zonas de atención | Backend, Web | `PATCH /api/v1/parametrizacion/zonas/{id}/estado` | `test_parametrizacion.py` | **aprobado** | — |
| RF-014 | Asignar estados posibles de reporte y orden | Backend, Web | `estados_sistema` en `parametrizacion.py`, `004` | `test_parametrizacion.py` | **aprobado** | — |
| RF-015 | Establecer tipos de evidencia admitidos | Backend, Web | `tipos_evidencia` en `parametrizacion.py`, `004` | `test_parametrizacion.py` | **aprobado** | D07 (tope de tamaño de archivo 1–50 MB) pendiente de ratificación. |
| RF-016 | Crear funcionarios y cuadrillas | Backend, Web | `POST /api/v1/cuentas`, `parametrizacion.py` (`cuadrillas`), `003`/`004` | `test_accounts.py`, `test_parametrizacion.py` | **aprobado** | — |
| RF-017 | Activar/desactivar funcionarios, cuadrillas y ciudadanos | Backend, Web | `PATCH /api/v1/cuentas/{id}/estado`, `cuadrillas/{id}/estado` | `test_accounts.py`, `test_parametrizacion.py` | **aprobado** | — |
| RF-018 | Modificar funcionarios, cuadrillas y ciudadanos | Backend, Web | `PATCH /api/v1/cuentas/{id}`, `cuadrillas/{id}` | `test_accounts.py`, `test_parametrizacion.py` | **aprobado** | — |
| RF-019 | Asociar capacidades y áreas responsables a cuadrillas | Backend, Web | `cuadrilla_capacidades`, `areas_responsables` en `parametrizacion.py` | `test_parametrizacion.py`, `test_ordenes.py` | **aprobado** | — |
| RF-020 | Registrar reporte urbano desde web o móvil | Backend, Web, Móvil | `POST /api/v1/reportes`, `web/src/Reportes.tsx`, `mobile/src/app/reportes.tsx`, `005` | `test_reportes.py`, móvil `reportes.ts`, Edge y Moto Edge 60 Fusion (`REP-2026-000001`, `REP-2026-000002` solo foto) | **aprobado** | `D04` ratificada y verificada físicamente en 12.2 (corrección de GPS y multipart nativo en `reportes.tsx`). |
| RF-021 | Registrar ubicación aproximada del problema | Backend, Web, Móvil | `ubicacion_texto` (mín. 3 chars) en `reportes.py`, web y móvil | `test_reportes.py` | **aprobado** | — |
| RF-022 | Agregar descripción del problema reportado | Backend, Web, Móvil | `descripcion` en `reportes.py`, web y móvil | `test_reportes.py` | **aprobado** | `D04` ratificada: 10–2000 chars sin foto, o 0–2000 chars con foto válida. |
| RF-023 | Seleccionar categoría para el reporte (funcionario) | Backend, Web | `PATCH /api/v1/reportes/{id}/clasificacion` | `test_reportes.py`, Edge | **aprobado** | — |
| RF-024 | Adjuntar fotografía opcional al reporte | Backend, Web, Móvil | `services/reportes.py`, `core/storage.py` (`sgip-evidencias`) | `test_reportes.py`, Supabase QA | **aprobado** | `web/src/Reportes.tsx` actualizado a `JPG/PNG/WEBP`; tope parametrizable `1–50 MB` (`D07`). |
| RF-025 | Generar identificador único para cada reporte | Backend, BD | `seq_reportes_codigo` (`REP-...`) + UUID en `005_reportes` | `test_reportes.py` | **aprobado** | — |
| RF-026 | Consultar estado actual de sus reportes (ciudadano) | Backend, Web, Móvil | `GET /api/v1/reportes/mios`, `GET /api/v1/reportes/{id}` | `test_reportes.py` | **aprobado** | — |
| RF-027 | Consultar historial, comentarios y evidencias | Backend, Web, Móvil | `GET /api/v1/reportes/{id}`, `GET .../evidencias/{id}`, `POST .../comentarios` | `test_reportes.py` | **aprobado** | — |
| RF-028 | Detectar posibles duplicados (zona, categoría, tiempo) | Backend, Web | `controllers/duplicados.py`, `006_duplicados`, `Duplicados.tsx` | `test_duplicados.py`, Edge | **aprobado** | — |
| RF-029 | Revisar y gestionar posibles duplicados (funcionario) | Backend, Web | `PATCH /api/v1/duplicados/{id}/revision`, `Duplicados.tsx` | `test_duplicados.py`, Edge | **aprobado** | La comparación visual es humana. La similitud automatizada se difirió en `RN-02`. |
| RF-030 | Enviar información del reporte a API real de IA | Backend | `services/ia.py` (`gemini-3.5-flash-lite`), `007_clasificacion_ia` | `test_ia.py` | **aprobado** | — |
| RF-031 | Proponer categoría si solo adjunta fotografía | Backend | `services/ia.py` | `test_ia.py` | **aprobado** | — |
| RF-032 | Proponer prioridad para el reporte | Backend | `services/ia.py` | `test_ia.py` | **aprobado** | — |
| RF-033 | Generar resumen del reporte cuando corresponda | Backend | `services/ia.py` | `test_ia.py` | **aprobado** | — |
| RF-034 | Mostrar recomendaciones IA antes de confirmar | Backend, Web | `recomendaciones_ia`, `web/src/ClasificacionIA.tsx` | `test_ia.py`, Edge | **aprobado** | — |
| RF-035 | Mostrar justificación básica de la recomendación IA | Backend, Web | `justificacion` en `recomendaciones_ia`, `ClasificacionIA.tsx` | `test_ia.py` | **aprobado** | — |
| RF-036 | Aceptar, modificar o rechazar recomendaciones IA | Backend, Web | `POST /api/v1/ia/recomendaciones/{id}/decision` | `test_ia.py` | **aprobado** | — |
| RF-037 | Crear orden de trabajo asociada a un reporte | Backend, Web | `POST /api/v1/ordenes`, `web/src/Ordenes.tsx`, `008_ordenes_trabajo` | `test_ordenes.py`, Edge | **aprobado** | — |
| RF-038 | Establecer prioridad de la orden según el reporte | Backend, Web | `services/ordenes.py`, `Ordenes.tsx` | `test_ordenes.py` | **aprobado** | — |
| RF-039 | Establecer fecha objetivo de atención | Backend, Web | `fecha_objetivo` en `ordenes.py`, `Ordenes.tsx` | `test_ordenes.py` | **aprobado** | — |
| RF-040 | Especificar recursos requeridos para la actividad | Backend, Web | `recursos_requeridos` (3–2000 chars) en `ordenes.py` | `test_ordenes.py` | **aprobado** | — |
| RF-041 | Asignar orden a cuadrilla compatible | Backend, Web | `PATCH /api/v1/ordenes/{id}/asignacion`, `cuadrillas-compatibles` | `test_ordenes.py`, Edge | **aprobado** | — |
| RF-042 | Aceptar orden de trabajo asignada (cuadrilla) | Backend, Móvil | `POST /api/v1/ordenes/mias/{id}/aceptar`, `mobile/src/app/ordenes.tsx` | `test_operacion_cuadrillas.py`, prueba física Inst. 09 | **aprobado** | — |
| RF-043 | Registrar inicio de actividad (cuadrilla) | Backend, Móvil | `POST .../actividades/{id}/iniciar`, `009_operacion_cuadrillas` | `test_operacion_cuadrillas.py`, prueba física Inst. 09 | **aprobado** | — |
| RF-044 | Pausar/reanudar actividad (cuadrilla) | Backend, Móvil | `POST .../pausar`, `POST .../reanudar`, `pausas_actividad` | `test_operacion_cuadrillas.py`, prueba física Inst. 09 | **aprobado** | — |
| RF-045 | Registrar cierre de actividad (cuadrilla) | Backend, Móvil | `POST .../finalizar`, `mobile/src/app/ordenes.tsx` | `test_operacion_cuadrillas.py`, prueba física Inst. 09 | **aprobado** | — |
| RF-046 | Conservar trazabilidad sobre cada orden | Backend, Web | `historial_orden`, `web/src/Ordenes.tsx` | `test_ordenes.py`, `test_operacion_cuadrillas.py`, Edge | **aprobado** | — |
| RF-047 | Registrar evidencias antes, durante y después | Backend, Móvil, Web | `POST .../evidencias` (`Idempotency-Key`, migración `012`), `GET .../evidencias/{id}`, `ordenes.tsx`, `Ordenes.tsx` | `test_operacion_cuadrillas.py` (idempotencia, concurrencia y pérdida de respuesta), `ordenes.test.mjs`, prueba física Moto Edge 60 Fusion (`antes`/`durante`/`despues` + reintento), Edge | **aprobado** | Verificado en 12.2 y 12.3 contra PostgreSQL y bucket privado `sgip-evidencias`. |
| RF-048 | Notificar al ciudadano cambios de estado | Backend, Web, Móvil | `notificaciones`, `010_seguimiento_comunicaciones`, `Notificaciones.tsx`, `notificaciones.tsx` | `test_seguimiento_comunicaciones.py`, Edge | **aprobado** | — |
| RF-049 | Solicitar información de seguimiento al ciudadano | Backend, Web, Móvil | `controllers/seguimiento.py`, `ReportFollowupPanel.tsx`, `seguimiento-reporte.tsx` | `test_informacion_validacion.py`, Edge | **aprobado** | — |
| RF-050 | Notificar al ciudadano cuando su caso sea cerrado | Backend, Web, Móvil | `reporte_historial_notificar_transicion` (`CIERRE`), `services/seguimiento.py` | `test_cierre_seguimiento.py`, Edge | **aprobado** | — |
| RF-051 | Permitir validación ciudadana de la atención | Backend, Web, Móvil | `validaciones_ciudadanas`, `seguimiento.py`, `seguimiento-reporte.tsx` | `test_informacion_validacion.py` | **aprobado** | `D09` ratificada: única valoración por ciudadano y reporte (ciclos múltiples aplazados). |
| RF-052 | Permitir reapertura de un reporte | Backend, Web, Móvil | `controllers/reaperturas.py`, `ReportReopeningPanel.tsx`, `reaperturas-reporte.tsx` | `test_seguimiento_comunicaciones.py`, Edge | **aprobado** | — |
| RF-053 | Conservar historial de estados y acciones del reporte | Backend, Web, Móvil | `reporte_historial`, `Reportes.tsx`, `mobile/src/app/reportes.tsx` | `test_reportes.py`, `test_seguimiento_comunicaciones.py` | **aprobado** | — |
| RF-054 | Panel de indicadores para funcionarios y administrador | Backend, Web | `GET /api/v1/indicadores`, `web/src/Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-055 | Consultar información agrupada por categoría | Backend, Web | `por_categoria` en `indicadores.py`, `Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-056 | Consultar información agrupada por zona | Backend, Web | `por_zona` en `indicadores.py`, `Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-057 | Mostrar indicadores de tiempos de atención | Backend, Web | `tiempos_atencion` en `indicadores.py`, `Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-058 | Identificar casos vencidos respecto a fecha objetivo | Backend, Web | `casos_vencidos` en `indicadores.py`, `011`, `Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-059 | Notificar casos vencidos a los funcionarios | Backend, Web | `lifespan` + `app/jobs/evaluar_vencimientos.py`, `POST .../evaluar`, `Notificaciones.tsx` | `test_indicadores.py`, Edge | **aprobado** | En despliegue serverless usar cron CLI `python -m app.jobs.evaluar_vencimientos`. |

## 2. Requerimientos No Funcionales (`RNF-01` a `RNF-18`)

| ID | Categoría | Descripción (Notion 3.2) | Evidencia y verificación | Estado | Pendientes / Notas |
| --- | --- | --- | --- | --- | --- |
| RNF-01 | Seguridad | Autenticación previa al acceso a funcionalidades protegidas | `401` verificado en todos los routers protegidos | **aprobado** | — |
| RNF-02 | Seguridad | Autorización basada en roles y permisos | `403` verificado por rol y propietario en web, móvil y API | **aprobado** | — |
| RNF-03 | Seguridad | Comunicaciones cliente-API mediante HTTPS | `HTTPSRedirectMiddleware` en prod, cookie `__Host-`, TLS `verify-full` en Supabase, BFF HTTPS en Render y Android Key Attestation + PoP ECDSA P-256 en APK firmado | **aprobado** | Verificado en producción (`13.3.2`). Claves compartidas previas retiradas del `.env` local. |
| RNF-04 | Seguridad | Validación de datos previa al procesamiento o almacenamiento | Pydantic + `RequestValidationError` (`422` sin eco) + firma binaria de imágenes | **aprobado** | — |
| RNF-05 | Seguridad | Protección de operaciones críticas en servidor | Transacciones `FOR UPDATE`, bloqueo consultivo y verificación de actor en servidor | **aprobado** | — |
| RNF-06 | Trazabilidad | Conservación de fechas, usuarios y operaciones realizadas | Tablas de auditoría e historiales `reporte_historial` / `historial_orden` | **aprobado** | — |
| RNF-07 | Integridad | Integridad de datos entre aplicaciones web y móvil | API central única + `psycopg` transacciones + FKs `ON DELETE RESTRICT` | **aprobado** | — |
| RNF-08 | Disponibilidad | Disponibilidad de la API al 99% (SLA) | Arquitectura desacoplada + CLI cron `app.jobs.evaluar_vencimientos` | **pendiente** | No comprobable mediante pruebas locales breves; requiere monitoreo en producción. |
| RNF-09 | Rendimiento | <= 2 s operaciones sencillas; <= 10 s operaciones complejas | Local `N=20`: `38.6–183.9 ms` / `51.9–63.7 ms`; Prod Render: `/indicadores` `1.14 s` (`<= 10 s`), `/reportes` `2.22 s`, reapertura `0.98 s`, arranque en frío medido de `32,281 s` con tres HTTP 503 previos | **parcial** | Cumple holgadamente en entorno local; en Render Free + red internacional presenta latencia ~`2.2 s` y cold start. |
| RNF-010 | Usabilidad | Claridad e identificación sencilla siguiendo WCAG | `skip-link`, ARIA, tablas textuales junto a gráficos, contraste y foco | **aprobado** | — |
| RNF-011 | Compatibilidad | Compatibilidad móvil con dispositivos soportados (Android, Expo SDK 58) | APK firmado `com.sgip.pereira.movil` y aceptación física en Moto Edge 60 Fusion (Android 17) | **aprobado** | Alcance móvil oficial: Android (`v1.0.0`); iOS excluido. |
| RNF-012 | Mantenibilidad | Organización modular del backend | Capas `controllers` / `services` / `repositories` / `schemas` / `jobs` | **aprobado** | — |
| RNF-013 | Interoperabilidad | Comunicación clientes-backend mediante API común | `web/` y `mobile/` consumen exclusivamente REST `/api/v1/*` | **aprobado** | — |
| RNF-014 | Calidad | Pruebas de integración entre web, móvil y API | `109` backend + `22` scripts (con parche Windows) + `5` BFF web + `16` móvil + aceptación física `13.3.2` en Render/Moto Edge 60 Fusion | **aprobado** | — |
| RNF-015 | Protección de Datos | Uso de datos ficticios o anonimizados en IA | `services/ia.py` envía datos anonimizados/ficticios a `gemini-3.5-flash-lite` | **aprobado** | — |
| RNF-016 | IA Responsable | Revisión humana y ausencia de ejecución autónoma | `test_ia.py`: recomendaciones quedan `PENDIENTE` hasta decisión humana | **aprobado** | — |
| RNF-017 | Manejo de Errores | Respuestas controladas ante errores | `401`/`403`/`404`/`409`/`422`/`503` con mensajes controlados y `NO_STORE` | **aprobado** | — |
| RNF-018 | Escalabilidad | Ampliación sin modificar completamente existentes | Migraciones incrementales `001`–`013` y módulos desacoplados | **aprobado** | — |

## 3. Restricciones y Reglas de Negocio (`RR-01`–`RR-10`, `RN-01`–`RN-02`)

| ID | Regla / Restricción (Notion 3.3 / 3.6) | Estado | Evidencia / Nota |
| --- | --- | --- | --- |
| RR-01 | IA no ejecuta operaciones críticas autónomamente | **aprobado** | `test_ia.py`. |
| RR-02 | Recomendaciones IA no se aplican sin confirmación humana | **aprobado** | `test_ia.py`. |
| RR-03 | Sin acceso a funcionalidades sin permisos del rol | **aprobado** | Pruebas negativas `403` en todos los módulos. |
| RR-04 | Ciudadano no consulta reportes ajenos | **aprobado** | `test_reportes.py`, `test_informacion_validacion.py`. |
| RR-05 | Detección de duplicado no confirma automáticamente | **aprobado** | `test_duplicados.py`. |
| RR-06 | Orden de trabajo siempre asociada a un reporte | **aprobado** | FK `NOT NULL` + `test_ordenes.py`. |
| RR-07 | Asignación exige cuadrilla compatible en capacidades y área | **aprobado** | `test_ordenes.py` (`422`). |
| RR-08 | Usuario solo una sesión activa en un único dispositivo | **aprobado** | Índice único parcial `sesiones_usuario_abierta_idx` + `test_sessions.py`. |
| RR-09 | Funcionario solo accede desde la web | **aprobado** | Verificado en producción (`13.3.2`): `201` en Web BFF (`__Host-sgip_session`) y rechazo `403` en APK Android. |
| RR-10 | Cuadrilla solo accede desde el móvil | **aprobado** | Verificado en producción (`13.3.2`): `201` en APK Android con PoP y rechazo `403` en Web BFF. |
| RN-01 | Duplicado por mismo ID, categoría y zona en < 1 minuto | **aprobado** | Vista `coincidencias_duplicados_rn01` + `test_duplicados.py`. |
| RN-02 | Identificación fotográfica en duplicación (opcional) | **aprobado** | `RN-02` ratificada: comparación visual humana asistida; CV/hashing aplazados. |

## Restricciones del sistema (Notion 3.5)

| IDs | Trazabilidad de implementación y evidencia |
| --- | --- |
| RS-001, RS-002, RS-003, RS-005, RS-012, RS-013 | Arquitectura Web + Android + FastAPI, API central y persistencia PostgreSQL. Véanse [arquitectura](arquitectura.md), [manual técnico](manual-tecnico.md) y [despliegue](despliegue-produccion.md). |
| RS-004, RS-010 | Integración y recorrido Android–Web comprobados en PA-04, con regresiones de backend, BFF y móvil. |
| RS-006, RS-007, RS-008, RS-014 | Gemini operativo como asistencia con revisión humana y trazabilidad. Véase [integración Gemini](integracion-gemini.md). |
| RS-009 | Seguridad de API y separación de roles verificadas en PA-02 y PA-03. Véase [D15](d15-canal-operativo.md). |
| RS-011 | Alcance académico y uso de datos ficticios o previamente anonimizados. |
