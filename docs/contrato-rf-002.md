# Contrato de autenticación RF-002

Este contrato aplica RF-002 y CU-02 sobre `develop` en `7ef296c`. El trabajo local anterior quedó inaccesible y el responsable autorizó reconstruir la funcionalidad faltante. El registro conserva el [contrato RF-001](contrato-rf-001.md). [Requerimientos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e) · [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8) · [Decisiones de Seguridad y Base del Sistema](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5)

## API central

Todas las solicitudes incluyen `X-SGIP-Canal: web` o `X-SGIP-Canal: movil`. El encabezado indica el transporte esperado. Los roles restringidos requieren además la prueba de canal descrita en la sección de QA.

| Operación | Entrada | Respuesta |
| --- | --- | --- |
| `POST /api/v1/sesiones` | JSON `{correo, contrasena}`. Correo normalizado y contraseña tal como se recibió. | `201` con identidad mínima y vigencias. Web recibe la cookie. Móvil nativo recibe `token` opaco en el JSON. |
| `GET /api/v1/sesiones/actual` | Credencial de sesión de su transporte. | `200` con identidad y vigencias actualizadas para una sesión válida. |
| `DELETE /api/v1/sesiones/actual` | Credencial de sesión de su transporte. | `204` tras revocar la sesión presentada. Web recibe la eliminación de su cookie cuando el cierre es válido. |

La identidad se devuelve como `{usuario: {id, nombre, correo, rol}, expira_en, inactiva_en}`, con fechas en ISO 8601. Un `401` cubre las credenciales incorrectas, las cuentas inexistentes o inactivas y las sesiones ausentes, alteradas, vencidas o revocadas. Un `403` deniega un canal. El contrato conserva la validación saneada `422` y usa `503` para indisponibilidad controlada. Las respuestas llevan `Cache-Control: no-store`.

La cookie web `__Host-sgip_session` se emite con `Secure`, `HttpOnly`, `SameSite=Lax` y `Path=/`. No se configura un dominio. Los cambios de estado solicitados desde navegador requieren un origen explícito autorizado. Las solicitudes nativas usan `Authorization: Bearer <token>`. Expo web usa el mismo transporte por cookie que Vite. En Android e iOS el token opaco se guarda en SecureStore. [Cookies en FastAPI](https://fastapi.tiangolo.com/advanced/response-cookies/) · [SecureStore para Expo SDK 57](https://docs.expo.dev/versions/v57.0.0/sdk/securestore.md)

## Sesión única y vigencia

Se verifican los hashes scrypt existentes y se conserva íntegro el nombre completo, UUID, correo, hash, estado, fecha de alta y auditoría de los ciudadanos. Las altas de RF-001 conservan el rol ciudadano y terminan sin abrir sesión.

Cada ingreso exitoso revoca y sustituye atómicamente la sesión anterior. La base conserva el hash SHA-256 del token aleatorio y los tiempos de creación, actividad, expiración y revocación. La sesión vence a las ocho horas de creación o a los treinta minutos de inactividad. Antes de aceptar una operación protegida, la API valida el token, la vigencia, la cuenta activa y el canal. Cerrar una sesión ya sustituida no altera la sesión nueva.

## Roles y canal en QA

| Rol | Canal | Estado del control |
| --- | --- | --- |
| Ciudadano | Web y móvil | Disponible con la credencial de su transporte. |
| Funcionario | Web | Requiere prueba de canal QA. |
| Administrador | Web | Requiere prueba de canal QA. Su rechazo desde móvil conserva una sesión web vigente. |
| Cuadrilla | Móvil | Requiere prueba de canal QA. |

Los flujos restringidos se prueban con `APP_ENV=qa` y claves de servidor distintas por canal, `SGIP_QA_WEB_KEY` y `SGIP_QA_MOVIL_KEY`. El comprobador del API presenta la clave en `X-SGIP-QA-Canal` desde el entorno aislado de prueba. Las aplicaciones no incluyen ni reciben esas claves. En los demás modos se deniega el ingreso de roles restringidos hasta definir el mecanismo operativo de canal. La aceptación de QA y la del dispositivo físico se documentan por separado.
