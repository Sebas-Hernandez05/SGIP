# Gestión de cuentas · contrato de implementación

RF-003, RF-004, RF-005 y RF-016 a RF-018 en el alcance de cuentas.
[Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e) ·
[CU-20 y CU-08](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8) ·
[UIW-10 y UIM-10](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a) ·
[Decisiones de seguridad](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5)

La administración web usa la sesión protegida de RF-002. Solo un
administrador activo con sesión válida de canal web puede ejercer los
permisos de cuentas. Para roles restringidos sigue aplicando el mecanismo
de comprobación de canal aprobado para QA. La interfaz utiliza la cookie
y no contiene claves QA. El responsable confirmó el 29/11/2026 que la
administración de esta entrega es web y que RF-005 móvil queda pendiente.
Confirmó también que el alta fija el rol según el tipo de cuenta y que
la matriz de permisos se versiona en la API. La edición conserva el rol.

El alta administrativa admite funcionario o cuenta de cuadrilla. Las
cuentas ciudadanas conservan el alta pública de RF-001. Se editan nombre
y correo o se cambia el estado de cuentas ciudadanas, de funcionario o
de cuadrilla. Las cuentas de administrador quedan fuera de esta gestión.
Las capacidades, membresías y áreas de la cuadrilla operativa pertenecen
a CU-08. El estado de la cuenta solo regula su autenticación.

## API

Todas las rutas están bajo `/api/v1/administracion/cuentas`, requieren
`X-SGIP-Canal: web`, la cookie de RF-002 y la prueba de canal web vigente.
Los cambios desde un navegador requieren un origen explícito autorizado.
Deben conservar `Cache-Control: no-store`.

| Método y ruta | Entrada | Respuesta |
| --- | --- | --- |
| `GET /` | `limite` de 1 a 100 (por defecto 50) y `desplazamiento` entero no negativo (por defecto 0). | `200` con `{cuentas, hay_mas}`, en orden descendente de fecha de alta y UUID. |
| `POST /` | `{nombre, correo, contrasena, rol}` con `rol` funcionario o cuadrilla. | `201` con la cuenta activa creada. |
| `PATCH /{id}` | `{nombre?, correo?}`, al menos un campo, sin nulos. | `200` con la cuenta actualizada. |
| `PATCH /{id}/estado` | `{estado}`, activo o inactivo. | `200` con la cuenta resultante. |

Las rutas de colección se exponen sin barra final. La representación de
cuenta incluye `id`, `nombre`, `correo`, `rol`, `estado` y
`fecha_registro`. El contrato de texto, correo y contraseña conserva la
normalización y validación de RF-001. No se devuelve hash ni token de
sesión en estas operaciones. Se devuelve `401` para sesión ausente,
revocada, vencida o cuenta autenticada inactiva, `403` para falta de rol,
origen o canal, `404` para una cuenta que la operación no pueda gestionar,
`409` para un correo ocupado, `422` para entrada inválida y `503` para
indisponibilidad controlada.

## Persistencia y auditoría

La migración `003_gestion_cuentas` agrega `auditoria_cuentas` con
`id`, `cuenta_id`, `actor_id`, `operacion` y `fecha`. Las operaciones
son `alta`, `edicion`, `activacion` y `desactivacion`.
Los eventos de registro existentes permanecen en `auditoria_ciudadanos`.
Cada modificación real y su evento se confirman juntos. Al desactivar
una cuenta se revoca su sesión vigente en la misma transacción con motivo
`desactivada`. Reactivar la cuenta requiere un ingreso nuevo. Las
solicitudes repetidas que dejan iguales los datos devuelven el estado
actual. La autorización se comprueba dentro de la transacción de la
operación protegida.
