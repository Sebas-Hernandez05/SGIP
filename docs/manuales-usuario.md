# Manuales de Usuario · SGIP

## 1. Manual del Ciudadano (Web y Android APK)
- **Canales habilitados:** Aplicación Web y Aplicación Móvil Android (`com.sgip.pereira.movil`).
- **Registro e inicio de sesión (`RF-001`, `RF-002`):**
  1. En **Crear cuenta**, ingresar nombre completo, correo electrónico y contraseña (12–128 caracteres). El registro no inicia sesión automáticamente.
  2. En **Ingresar**, autenticar con correo y contraseña. Solo se permite una sesión activa por cuenta (`RR-08`).
- **Crear y seguir reportes (`RF-020`–`RF-027`, `RF-048`–`RF-053`):**
  1. Pulsar **+ Reportar**, ingresar ubicación textual (y coordenadas GPS opcionales), descripción y/o fotografía opcional (`JPG`/`PNG`/`WEBP`).
  2. Consultar el estado (`recibido`, `clasificado`, `en_atencion`, `resuelto`, `cerrado`), historial de cambios, comentarios y evidencias únicamente de los reportes propios (`RR-04`).
  3. Responder solicitudes de información desde **Seguimiento**, recibir notificaciones en el buzón interno, valorar la atención al cierre (`satisfactoria` / `insatisfactoria`) y solicitar reapertura si el problema persiste.

## 2. Manual del Funcionario (Exclusivo Web · `RR-09`)
- **Acceso:** únicamente mediante la Aplicación Web con cookie `__Host-sgip_session` respaldada por el BFF. El acceso desde Android es rechazado (`403`).
- **Clasificación asistida por IA y manual (`RF-028`–`RF-036`):**
  1. Abrir un reporte en estado `recibido` y consultar la recomendación generada por Gemini (`GET /api/v1/reportes/{id}/ia`).
  2. Aprobar o modificar la categoría y prioridad propuestas (`PATCH /api/v1/ia/recomendaciones/{id}/decision`) o clasificar manualmente (`PATCH /api/v1/reportes/{id}/clasificacion`). La IA nunca clasifica ni cierra casos sin confirmación humana (`RR-01`, `RR-02`).
- **Duplicados, órdenes de trabajo y cierre (`RF-028`–`RF-041`, `RF-049`–`RF-051`):**
  1. Revisar candidatos en **Duplicados** (`RN-01`: mismo ciudadano, categoría y zona en `< 60 s`) y confirmar o descartar manualmente (`RR-05`).
  2. Crear órdenes de trabajo asociadas a un reporte (`RR-06`), seleccionar una cuadrilla compatible en área y capacidades (`RR-07`), solicitar información al ciudadano si se requiere, confirmar resolución (`resuelto`) y ejecutar el cierre definitivo (`cerrado`).
  3. Consultar el panel de **Indicadores** y disparar/revisar alertas de vencimiento (`RF-054`–`RF-059`).

## 3. Manual del Administrador (Exclusivo Web · `UIM-10` excluido)
- **Gestión de cuentas (`RF-016`–`RF-018`):** crear cuentas de `funcionario` y `cuadrilla`, editar datos y activar o desactivar cuentas (`administrador`, `funcionario`, `cuadrilla`, `ciudadano`). Al desactivar una cuenta, su sesión activa se revoca en la misma transacción.
- **Parametrización (`RF-006`–`RF-015`, `RF-019`):** administrar categorías, prioridades, zonas, acuerdos de atención, tipos de evidencia, áreas responsables, capacidades y conformación de cuadrillas.
- **Indicadores y seguridad móvil:** visualizar indicadores globales (`RF-054`) y revocar dispositivos Android atestados comprometidos o extraviados (`POST /api/v1/sesiones/movil/dispositivos/{id}/revocar`).

## 4. Manual de la Cuadrilla de Campo (Exclusivo Android APK · `RR-10`)
- **Acceso:** únicamente desde la aplicación Android firmada (`com.sgip.pereira.movil`) con atestación hardware-backed TEE/StrongBox y firma PoP. El acceso desde Web es rechazado (`403`).
- **Atención en campo (`RF-042`–`RF-047`):**
  1. En **Órdenes de mi cuadrilla (`UIM-05`)**, revisar las órdenes asignadas y pulsar **Aceptar orden**.
  2. Gestionar cada actividad: **Iniciar**, **Pausar** (con motivo obligatorio), **Reanudar** y **Finalizar**.
  3. Adjuntar fotografías de evidencia (`antes`, `durante` y `después`); ante fallos de red, la app conserva el encabezado `Idempotency-Key` para reintentar sin duplicar registros ni archivos.
