# Documentación de la API Central · SGIP (`/api/v1`)

Todos los clientes (Web vía BFF y Android APK) consumen exclusivamente FastAPI (`/api/v1`). Respuestas protegidas incluyen `Cache-Control: no-store`.

## 1. Autenticación y cabeceras por canal
- **Salud:** `GET /api/v1/salud` → `{"ok": true}` (sin autenticación).
- **Web (vía BFF mismo-origen):** cookie `__Host-sgip_session` (`HttpOnly; Secure; SameSite=Lax`) + `Origin` permitido + `X-SGIP-Canal: web` + `X-SGIP-Canal-Ts` + `X-SGIP-Canal-Firma` (HMAC-SHA256).
- **Móvil Android (APK `com.sgip.pereira.movil`):** `Authorization: Bearer <token>` + `X-SGIP-Canal: movil` + `X-SGIP-Dispositivo-Id`, `X-SGIP-Movil-Ts`, `X-SGIP-Movil-Nonce`, `X-SGIP-Movil-Firma` (PoP ECDSA P-256).

## 2. Inventario de Endpoints
| Módulo | Método y ruta | Roles permitidos | Propósito |
| --- | --- | --- | --- |
| Registro | `POST /api/v1/ciudadanos` | Público | Registro ciudadano (`RF-001`, sin sesión automática). |
| Atestación móvil | `POST /api/v1/sesiones/movil/desafio` | Android | Emite desafío único (`60 s`). |
| Atestación móvil | `POST /api/v1/sesiones/movil/registrar-dispositivo` | Android | Verifica cadena X.509 + OID Google y registra `dispositivo_id`. |
| Atestación móvil | `POST /api/v1/sesiones/movil/dispositivos/{dispositivo_id}/revocar` | Administrador (Web) | Revoca dispositivo Android y su sesión activa. |
| Sesiones | `POST /api/v1/sesiones`, `GET /api/v1/sesiones/actual`, `DELETE /api/v1/sesiones/actual` | Según canal (`RR-09`/`RR-10`) | Login (sesión única `RR-08`), consulta y cierre. |
| Cuentas | `GET/POST /api/v1/administracion/cuentas`, `PATCH .../{id}`, `PATCH .../{id}/estado` | Administrador (Web) | Gestión de cuentas y activación/desactivación (`RF-016`–`RF-018`). |
| Parametrización | `GET/POST/PATCH /api/v1/administracion/parametrizacion/{acuerdos,cuadrillas,...}` | Administrador (Web) | Catálogos, acuerdos, cuadrillas y miembros (`RF-006`–`RF-019`). |
| Reportes | `POST /api/v1/reportes`, `GET .../mios`, `GET .../catalogos`, `GET /api/v1/reportes`, `GET .../{id}`, `POST .../{id}/comentarios`, `PATCH .../{id}/clasificacion`, `GET .../{id}/evidencias/{eid}` | Ciudadano / Funcionario | Alta con foto, consulta, clasificación manual y descarga privada. |
| Duplicados | `GET /api/v1/duplicados`, `GET .../{id}`, `PATCH .../{id}/revision` | Funcionario (Web) | Revisión manual de candidatos `RN-01` (`RR-05`). |
| IA Gemini | `GET /api/v1/ia/recomendaciones`, `GET /api/v1/reportes/{id}/ia`, `POST /api/v1/reportes/{id}/ia/recomendar`, `PATCH /api/v1/ia/recomendaciones/{id}/decision` | Funcionario (Web) | Consulta y decisión humana sobre sugerencias (`RR-01`, `RR-02`). |
| Órdenes | `GET /api/v1/ordenes`, `POST /api/v1/ordenes`, `GET .../{id}`, `GET .../cuadrillas-compatibles`, `PATCH .../asignacion`, `GET .../catalogos` | Funcionario (Web) | Creación y asignación compatible (`RR-06`, `RR-07`). |
| Cuadrillas | `GET /api/v1/ordenes/mias`, `GET .../mias/{id}`, `POST .../aceptar`, `POST .../actividades/{aid}/{iniciar,pausar,reanudar,finalizar}`, `POST .../evidencias` (`Idempotency-Key`), `GET /api/v1/ordenes/{id}/evidencias/{eid}` | Cuadrilla (Android) / Funcionario | Operación en campo, evidencias `antes`, `durante` y `despues` idempotentes. |
| Seguimiento | `GET /api/v1/reportes/{id}/seguimiento`, `POST .../solicitudes-informacion`, `POST .../solicitudes-informacion/{solicitud_id}/respuesta`, `POST .../resolver`, `POST .../cerrar`, `POST .../validacion` | Ciudadano / Funcionario | Comunicación, cierre, valoración y reapertura (`RF-049`–`RF-053`). |
| Reaperturas | `GET/POST /api/v1/reportes/{id}/reaperturas`, `PATCH /api/v1/reportes/{id}/reaperturas/{solicitud_id}` | Ciudadano / Funcionario | Solicitud y decisión de reapertura (`RF-052`). |
| Notificaciones | `GET /api/v1/notificaciones`, `POST /api/v1/notificaciones/{id}/leer` | Autenticados | Buzón interno de notificaciones (`RF-048`, `RF-059`). |
| Indicadores | `GET /api/v1/indicadores`, `POST /api/v1/indicadores/vencimientos/evaluar` | Funcionario / Admin (Web) | Panel de indicadores y evaluación manual de vencimientos (`RF-054`–`RF-059`). |

Los contratos detallados por dominio permanecen en `docs/contrato-*.md`.
