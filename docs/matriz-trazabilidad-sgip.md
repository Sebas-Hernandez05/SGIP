# Matriz de trazabilidad integral · SGIP (Instrucción 12.1)

Auditoría integral sobre `develop` (`1a5c99c3adecd463f0f2b667c0075fd647b99645`) y `entrega/integracion-final`.
Estados: **aprobado** (implementación + evidencia verificable), **parcial** (implementado con limitación/pendiente acotado), **pendiente** (requiere decisión o aceptación física 12.2 / producción), **no aplicable** (con justificación).

> **Estado de avance:** auditoría de la instrucción 12.1 completada (entrega intermedia); decisiones pendientes de ratificación y aceptación física integral 12.2 todavía incompletas.
> **Conciliación de referencias históricas:** el antiguo `RF-037` sobre límites de la IA fue reubicado en la sección 3.3 y actualmente corresponde a `RR-01` (los antiguos `RF-038` a `RF-067` pasaron a `RF-037` a `RF-066` en la renumeración histórica, y la tabla vigente de la sección 3.1 de Notion consolida `RF-001`–`RF-059`, es decir 59 requisitos funcionales). Asimismo, `CU-25` y `CU-26` figuran en la matriz y referencias cruzadas de casos de uso aunque su tabla detallada no fue formalizada por separado en Notion; las evidencias históricas previas se conservan sin renumerar.

## 1. Requerimientos Funcionales (`RF-001` a `RF-059`)

| ID | Descripción resumida | Componente | Implementación principal | Evidencia verificable | Estado | Pendientes / Notas |
| --- | --- | --- | --- | --- | --- | --- |
| RF-001 | Registro de ciudadano | Backend, Web, Móvil | `controllers/citizens.py`, `services/citizens.py`, `web/src/App.tsx`, `mobile/src/app/index.tsx`, `001_ciudadanos` | `test_registration.py`, `web`/`mobile` tests, Edge | **aprobado** | — |
| RF-002 | Inicio de sesión web y móvil | Backend, Web, Móvil | `controllers/sessions.py`, `services/sessions.py`, `web/src/Login.tsx`, `mobile/src/app/ingresar.tsx`, `002_sesiones_usuario` | `test_sessions.py`, móvil `session.ts` tests, Edge | **parcial** | D15 en producción (QA verificado con `X-SGIP-QA-Canal`). |
| RF-003 | Control de acceso por roles y sesión activa | Backend | `services/sessions.py`, `repositories/sessions.py` | `test_sessions.py`, `test_accounts.py`, todos los módulos | **aprobado** | — |
| RF-004 | Registro de auditoría y trazabilidad | Backend, BD | `auditoria_ciudadanos`, `auditoria_cuentas`, `auditoria_parametrizacion`, `reporte_historial`, `historial_orden` | Pruebas de rollback y auditoría por módulo | **aprobado** | — |
| RF-005 | Cierre de sesión y revocación de token | Backend, Web, Móvil | `DELETE /api/v1/sesiones/actual`, `web/src/Login.tsx`, `mobile/src/services/session.ts` | `test_sessions.py`, móvil `session.ts` tests | **aprobado** | — |
| RF-006 | Consulta de sesión actual | Backend, Web, Móvil | `GET /api/v1/sesiones/actual` | `test_sessions.py`, móvil `session.ts` tests | **aprobado** | — |
| RF-007 | Consulta administrativa de cuentas | Backend, Web | `controllers/accounts.py`, `web/src/Accounts.tsx` | `test_accounts.py`, Edge | **parcial** | UIM-10 (gestión admin móvil) pendiente de exclusión/inclusión definitiva. |
| RF-008 | Creación administrativa de cuentas (funcionario/cuadrilla/admin) | Backend, Web | `POST /api/v1/cuentas`, `web/src/Accounts.tsx`, `003_gestion_cuentas` | `test_accounts.py`, Edge | **aprobado** | — |
| RF-009 | Edición de cuentas y activación/desactivación | Backend, Web | `PATCH /api/v1/cuentas/{id}`, `PATCH .../estado` | `test_accounts.py`, revocación inmediata de sesión | **aprobado** | — |
| RF-010 | Parametrización de categorías | Backend, Web | `controllers/parametrizacion.py`, `web/src/Parametrizacion.tsx`, `004_parametrizacion` | `test_parametrizacion.py` | **aprobado** | — |
| RF-011 | Parametrización de prioridades | Backend, Web | `prioridades` en `parametrizacion.py`, `004_parametrizacion` | `test_parametrizacion.py` | **aprobado** | Pendiente ratificar límites/plazos de prioridades (D07). |
| RF-012 | Parametrización de zonas | Backend, Web | `zonas` en `parametrizacion.py`, `004_parametrizacion` | `test_parametrizacion.py` | **aprobado** | — |
| RF-013 | Parametrización de estados del sistema | Backend, Web | `estados_sistema` en `parametrizacion.py`, `004_parametrizacion` | `test_parametrizacion.py` | **aprobado** | — |
| RF-014 | Acuerdos de atención y tipos de evidencia | Backend, Web | `acuerdos_atencion`, `tipos_evidencia` en `parametrizacion.py` | `test_parametrizacion.py` | **aprobado** | Pendiente ratificar tope global de tamaño de evidencia (1–50 MB param.). |
| RF-015 | Parametrización de áreas responsables | Backend, Web | `areas_responsables` en `parametrizacion.py` | `test_parametrizacion.py` | **aprobado** | — |
| RF-016 | Parametrización de capacidades técnicas | Backend, Web | `capacidades` en `parametrizacion.py` | `test_parametrizacion.py` | **aprobado** | — |
| RF-017 | Gestión de cuadrillas | Backend, Web | `cuadrillas`, `cuadrilla_capacidades` en `parametrizacion.py` | `test_parametrizacion.py` | **aprobado** | — |
| RF-018 | Gestión de miembros y líder de cuadrilla | Backend, Web | `cuadrilla_miembros` en `parametrizacion.py` | `test_parametrizacion.py` | **aprobado** | — |
| RF-019 | Asignación/validación de áreas y capacidades | Backend, Web | `parametrizacion.py`, `ordenes.py` | `test_parametrizacion.py`, `test_ordenes.py` | **aprobado** | — |
| RF-020 | Registro de reporte ciudadano | Backend, Web, Móvil | `POST /api/v1/reportes`, `web/src/Reportes.tsx`, `mobile/src/app/reportes.tsx`, `005_reportes` | `test_reportes.py`, móvil `reportes.ts` tests, Edge | **parcial** | Pendiente ratificar regla final descripción vs solo foto (D04) y prueba física 12.2. |
| RF-021 | Ubicación manual en reporte ciudadano | Backend, Web, Móvil | `ubicacion_texto` (min 3 chars) en `reportes.py`, web y móvil | `test_reportes.py` | **aprobado** | — |
| RF-022 | Descripción del problema | Backend, Web, Móvil | `descripcion` en `reportes.py`, web y móvil | `test_reportes.py` | **parcial** | D04: actualmente admite foto sin descripción >= 10 chars. |
| RF-023 | Clasificación manual por funcionario | Backend, Web | `PATCH /api/v1/reportes/{id}/clasificacion` | `test_reportes.py`, Edge | **aprobado** | — |
| RF-024 | Evidencia fotográfica inicial privada | Backend, Web, Móvil | `services/reportes.py`, `core/storage.py` (`sgip-evidencias`), `GET .../evidencias/{id}` | `test_reportes.py`, `test_operacion_cuadrillas.py` | **aprobado** | — |
| RF-025 | Consulta propia de reportes (ciudadano) | Backend, Web, Móvil | `GET /api/v1/reportes/mios`, `GET /api/v1/reportes/{id}` | `test_reportes.py` | **aprobado** | — |
| RF-026 | Consulta operativa de reportes (funcionario/admin) | Backend, Web | `GET /api/v1/reportes`, `web/src/Reportes.tsx` | `test_reportes.py` | **aprobado** | — |
| RF-027 | Comentarios en reportes | Backend, Web, Móvil | `POST /api/v1/reportes/{id}/comentarios`, `reporte_comentarios` | `test_reportes.py` | **aprobado** | — |
| RF-028 | Detección de posibles duplicados (RN-01) | Backend, Web | `controllers/duplicados.py`, `services/duplicados.py`, `006_duplicados`, `web/src/Duplicados.tsx` | `test_duplicados.py`, Edge | **aprobado** | — |
| RF-029 | Revisión humana de duplicados (confirmar/descartar) | Backend, Web | `POST /api/v1/duplicados/{id}/decision`, `web/src/Duplicados.tsx` | `test_duplicados.py`, Edge | **parcial** | RN-02 (similitud automatizada de fotos) pendiente de definición. |
| RF-030 | Clasificación asistida por IA (Gemini API) | Backend | `services/ia.py` (`gemini-3.5-flash-lite`), `007_clasificacion_ia` | `test_ia.py` | **aprobado** | — |
| RF-031 | Registro de ejecuciones y fallos de IA | Backend | `ejecuciones_ia` en `repositories/ia.py` | `test_ia.py` | **aprobado** | — |
| RF-032 | Propuesta/recomendación separada de confirmación | Backend, Web | `recomendaciones_ia`, `web/src/ClasificacionIA.tsx` | `test_ia.py`, Edge | **aprobado** | — |
| RF-033 | Revisión humana: aceptar recomendación IA | Backend, Web | `POST /api/v1/ia/recomendaciones/{id}/decision` | `test_ia.py` | **aprobado** | — |
| RF-034 | Revisión humana: modificar recomendación IA | Backend, Web | `POST /api/v1/ia/recomendaciones/{id}/decision` | `test_ia.py` | **aprobado** | — |
| RF-035 | Revisión humana: rechazar recomendación IA | Backend, Web | `POST /api/v1/ia/recomendaciones/{id}/decision` | `test_ia.py` | **aprobado** | — |
| RF-036 | Fallback manual si falla proveedor IA | Backend, Web | `services/ia.py`, `ClasificacionIA.tsx`, `Reportes.tsx` | `test_ia.py` | **aprobado** | — |
| RF-037 | Creación de orden de trabajo asociada a reporte | Backend, Web | `POST /api/v1/ordenes`, `web/src/Ordenes.tsx`, `008_ordenes_trabajo` | `test_ordenes.py`, Edge | **aprobado** | — |
| RF-038 | Prioridad derivada automáticamente del reporte | Backend, Web | `services/ordenes.py`, `Ordenes.tsx` | `test_ordenes.py` | **aprobado** | — |
| RF-039 | Fecha objetivo de la orden | Backend, Web | `fecha_objetivo` en `ordenes.py`, `Ordenes.tsx` | `test_ordenes.py` | **aprobado** | — |
| RF-040 | Recursos requeridos en orden de trabajo | Backend, Web | `recursos_requeridos` (3–2000 chars) en `ordenes.py` | `test_ordenes.py` | **aprobado** | — |
| RF-041 | Asignación compatible de cuadrilla | Backend, Web | `PATCH /api/v1/ordenes/{id}/asignacion`, `cuadrillas-compatibles` | `test_ordenes.py`, Edge | **aprobado** | — |
| RF-042 | Consulta móvil de órdenes de la cuadrilla | Backend, Móvil | `GET /api/v1/ordenes/mias`, `mobile/src/app/ordenes.tsx` | `test_ordenes.py`, prueba física Inst. 09 | **aprobado** | — |
| RF-043 | Aceptación e inicio de actividades en campo | Backend, Móvil | `POST .../aceptar`, `POST .../actividades/{id}/iniciar`, `009_operacion_cuadrillas` | `test_operacion_cuadrillas.py`, prueba física Inst. 09 | **aprobado** | — |
| RF-044 | Pausa y reanudación de actividades con motivo | Backend, Móvil | `POST .../pausar`, `POST .../reanudar`, `pausas_actividad` | `test_operacion_cuadrillas.py`, prueba física Inst. 09 | **aprobado** | — |
| RF-045 | Cierre de actividades con actualización controlada | Backend, Móvil | `POST .../finalizar`, `mobile/src/app/ordenes.tsx` | `test_operacion_cuadrillas.py`, prueba física Inst. 09 | **aprobado** | — |
| RF-046 | Trazabilidad de órdenes, actividades y pausas | Backend, Web | `historial_orden`, `web/src/Ordenes.tsx` | `test_ordenes.py`, `test_operacion_cuadrillas.py`, Edge | **aprobado** | — |
| RF-047 | Evidencias de campo antes, durante y después | Backend, Móvil, Web | `POST .../evidencias`, `GET .../evidencias/{id}`, `mobile/src/app/ordenes.tsx`, `Ordenes.tsx` | `test_operacion_cuadrillas.py`, prueba física (`durante`/`despues`), Edge | **parcial** | Captura física del momento `antes` y reintento en campo pendientes para Inst. 12.2. |
| RF-048 | Buzón interno de notificaciones | Backend, Web, Móvil | `controllers/notificaciones.py`, `010_seguimiento_comunicaciones`, `web/src/Notificaciones.tsx`, `mobile/src/app/notificaciones.tsx` | `test_seguimiento_comunicaciones.py`, Edge | **aprobado** | — |
| RF-049 | Solicitudes y respuestas de información adicional | Backend, Web, Móvil | `controllers/seguimiento.py`, `ReportFollowupPanel.tsx`, `seguimiento-reporte.tsx` | `test_informacion_validacion.py`, Edge | **aprobado** | — |
| RF-050 | Confirmación de resolución y cierre explícito | Backend, Web | `services/seguimiento.py`, `ReportFollowupPanel.tsx` | `test_cierre_seguimiento.py`, Edge | **aprobado** | — |
| RF-051 | Validación ciudadana del reporte cerrado | Backend, Web, Móvil | `validaciones_ciudadanas`, `seguimiento.py`, `seguimiento-reporte.tsx` | `test_informacion_validacion.py` | **parcial** | Valoraciones por múltiples ciclos tras reapertura aplazadas (D09). |
| RF-052 | Solicitud y decisión de reapertura | Backend, Web, Móvil | `controllers/reaperturas.py`, `ReportReopeningPanel.tsx`, `reaperturas-reporte.tsx` | `test_seguimiento_comunicaciones.py`, Edge | **aprobado** | — |
| RF-053 | Historial visible de reporte y seguimiento | Backend, Web, Móvil | `reporte_historial`, `Reportes.tsx`, `mobile/src/app/reportes.tsx` | `test_reportes.py`, `test_seguimiento_comunicaciones.py` | **aprobado** | — |
| RF-054 | Panel de indicadores para funcionarios y administrador | Backend, Web | `GET /api/v1/indicadores`, `web/src/Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-055 | Agrupación de indicadores por categoría | Backend, Web | `por_categoria` en `indicadores.py`, `Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-056 | Agrupación de indicadores por zona | Backend, Web | `por_zona` en `indicadores.py`, `Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-057 | Indicadores de tiempos de atención | Backend, Web | `tiempos_atencion` en `indicadores.py`, `Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-058 | Identificación de casos vencidos | Backend, Web | `casos_vencidos` en `indicadores.py`, `011_indicadores_vencimientos`, `Indicadores.tsx` | `test_indicadores.py`, Edge | **aprobado** | — |
| RF-059 | Notificaciones automáticas de vencimiento a funcionarios | Backend, Web | `lifespan` + `app/jobs/evaluar_vencimientos.py`, `POST .../vencimientos/evaluar`, `Notificaciones.tsx` | `test_indicadores.py`, Edge | **aprobado** | En despliegue serverless requiere cron CLI externo (`app.jobs.evaluar_vencimientos`). |

## 2. Requerimientos No Funcionales (`RNF-01` a `RNF-18`)

| ID | Descripción resumida | Evidencia y verificación | Estado | Pendientes / Notas |
| --- | --- | --- | --- | --- |
| RNF-01 | Autenticación previa a funciones protegidas | `401` verificado en todos los routers protegidos | **aprobado** | — |
| RNF-02 | Autorización por rol y pertenencia | `403` verificado en web, móvil y API por recurso | **aprobado** | — |
| RNF-03 | Contraseñas cifradas (hash seguro) | `scrypt` con sal en `app/core/security.py` | **aprobado** | — |
| RNF-04 | Validación de entradas y rechazo controlado | Pydantic + `RequestValidationError` (`422` sin eco de contraseña) | **aprobado** | — |
| RNF-05 | Protección de credenciales y secretos | `.env` fuera de Git; `NO_SECRETS_IN_STAGED_DIFF` | **parcial** | Rotación coordinada de claves QA antes de despliegue definitivo. |
| RNF-06 | Integridad referencial y transacciones atómicas | `psycopg` transactions + `FOR UPDATE` + FKs `ON DELETE RESTRICT` | **aprobado** | — |
| RNF-07 | Almacenamiento privado de evidencias | Bucket privado `sgip-evidencias`, descarga autenticada por API | **aprobado** | — |
| RNF-08 | Comunicación segura (HTTPS / CORS explícito) | `HTTPSRedirectMiddleware` en prod, `__Host-` cookie, CORS estricto | **parcial** | D15 operativo pendiente en producción. |
| RNF-09 | Tiempos de respuesta (<= 2 s simples, <= 10 s complejas) | Benchmark local reproducible: simples `35–214 ms`, complejas `45–73 ms` (`215 ms` 5x conc.) | **aprobado** | — |
| RNF-10 | Disponibilidad objetivo del 99 % | Arquitectura desacoplada + bloqueo consultivo + CLI cron | **pendiente** | No demostrable en pruebas locales breves; requiere monitoreo en despliegue. |
| RNF-11 | Usabilidad y accesibilidad web (UIW) | `skip-link`, ARIA, tablas textuales junto a gráficos, contraste y foco | **aprobado** | — |
| RNF-12 | Usabilidad móvil (UIM, Expo SDK 58) | Expo Router, etiquetas accesibles, estados de carga/error | **parcial** | Pendiente aceptación física integral en Moto Edge 60 Fusion (12.2). |
| RNF-13 | Compatibilidad multiplataforma móvil (Android/iOS) | `expo export --platform android` (1642 mód.) e `ios` (1537 mód.) en 0 | **aprobado** | — |
| RNF-14 | Mantenibilidad modular por capas | Separación `controllers` / `services` / `repositories` / `schemas` | **aprobado** | — |
| RNF-15 | Consumo exclusivo externo de Gemini API sin datos personales | `services/ia.py` envía datos anonimizados/ficticios a `gemini-3.5-flash-lite` | **aprobado** | — |
| RNF-16 | Tolerancia a fallos de servicios externos (IA y Storage) | Fallos controlados (`503`), sin mutación ni objetos huérfanos | **aprobado** | — |
| RNF-17 | Trazabilidad y observabilidad de pruebas y entregas | `.trace/*.md`, `scripts/entrega.py`, Notion y CI | **aprobado** | — |
| RNF-18 | Portabilidad del entorno de desarrollo y CI | GitHub Actions (`Backend`, `Web`, `Móvil`) + scripts Windows/macOS | **aprobado** | — |

## 3. Restricciones y Reglas de Negocio (`RR-01`–`RR-10`, `RN-01`–`RN-02`)

| ID | Regla / Restricción | Estado | Evidencia / Nota |
| --- | --- | --- | --- |
| RR-01 | Gemini no clasifica ni cierra ni crea órdenes autónomamente | **aprobado** | `test_ia.py`: toda recomendación queda `PENDIENTE` hasta decisión humana. |
| RR-02 | Fallo de IA no bloquea operación ni aplica cambios | **aprobado** | `test_ia.py`: error proveedor conserva `ejecuciones_ia` sin tocar reporte. |
| RR-03 | Web y móvil consumen exclusivamente la API central | **aprobado** | `web/` y `mobile/` sin acceso directo a BD ni Storage. |
| RR-04 | Ciudadano solo consulta/valora sus propios reportes | **aprobado** | `test_reportes.py`, `test_informacion_validacion.py` (`403` ajenos). |
| RR-05 | Duplicados candidatos no fusionan ni cierran automáticamente | **aprobado** | `test_duplicados.py`. |
| RR-06 | Toda orden pertenece a un reporte válido | **aprobado** | FK `NOT NULL` + `test_ordenes.py`. |
| RR-07 | Asignación exige cuadrilla activa, área y capacidades | **aprobado** | `test_ordenes.py` (`422` incompatible/inactiva). |
| RR-08 | Máximo una sesión vigente; funcionario web / cuadrilla móvil | **parcial** | Sesión única aprobada; D15 operativo pendiente en producción. |
| RR-09 | Control de concurrencia e idempotencia en transiciones | **aprobado** | `FOR UPDATE`, índices únicos parciales y pruebas `Barrier(2)`. |
| RR-10 | Finalizar actividad/orden no cierra reporte automáticamente | **aprobado** | `test_operacion_cuadrillas.py`, `test_cierre_seguimiento.py`. |
| RN-01 | Detección de duplicados por categoría, zona y cercanía temporal | **aprobado** | Vista `coincidencias_duplicados_rn01` + `test_duplicados.py`. |
| RN-02 | Comparación visual / similitud automatizada de fotografías | **pendiente** | Decisión pendiente de alcance; actualmente comparación visual asistida desde API. |
