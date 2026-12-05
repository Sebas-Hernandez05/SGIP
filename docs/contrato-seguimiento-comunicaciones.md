# Seguimiento, comunicaciones, validación y reapertura

Fuentes de requisitos y diseño

- [Requerimientos específicos, RF-048–053](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e).
- [Casos de uso CU-15, CU-16, CU-17, CU-18 y CU-24](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8). El catálogo de requisitos vigente prevalece para los números RF. Se mantiene la numeración de los CU.
- [Modelo 5.3, secciones 9–11 y pantallas 5.4](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a), [diagrama corregido](../ref/SGIP_Diagrama_ER_Corregido.html) y [mockups](../ref/SGIP-Mockups.html).

## Buzón interno y seguimiento

RF-048 comunica al propietario las transiciones registradas de su reporte. CU-15 y RF-053 conservan la consulta del historial, comentarios y evidencias con los permisos vigentes. Las acciones que registran el mismo estado conservan su historial y no generan aviso de transición. Tampoco se generan avisos retroactivos. La lectura del buzón no cambia el estado del reporte ni el de otros destinatarios.

El mensaje y sus destinatarios se persisten en la misma transacción que el evento que los genera. La recepción por el mecanismo interno se registra individualmente como enviada en la publicación al buzón. La lectura requiere una acción explícita del destinatario. Un evento y una persona reciben una sola copia. Un fallo de persistencia se revierte junto con su evento. El modelo conserva el estado, intentos, envío, fallo y lectura individuales. Los clientes consumen el buzón exclusivamente por la API central.

### API y persistencia

- GET /api/v1/notificaciones admite solo_no_leidas (por defecto false), limite (1–100, por defecto 50) y offset (0 o superior). Devuelve items, total_no_leidas (sobre todo el buzón propio) y hay_mas. Las filas aparecen por fecha e ID descendentes.
- POST /api/v1/notificaciones/{id}/leer devuelve el elemento actualizado y conserva la primera fecha de lectura al repetir la petición. Una notificación ajena o inexistente devuelve 404, y una petición sin sesión válida devuelve 401.
- Cada item contiene id, tipo, mensaje, reporte_id, orden_id, creada_en y leida_en. Los identificadores de contexto y la fecha de lectura admiten null. Se mantienen los canales de sesión existentes y los permisos del contexto enlazado.
- Tablas notificaciones (id, evento_clave, tipo, canal, mensaje, reporte_id, orden_id, creada_en) y notificacion_destinatarios (notificacion_id, usuario_id, estado, intentos, ultimo_intento_en, enviada_en, error, leida_en). Un evento usa exactamente un contexto. El buzón expone filas ENVIADA del usuario autenticado.
- La función SQL crear_notificacion_interna(evento_clave text, tipo text, mensaje text, reporte_id uuid, orden_id uuid, destinatarios uuid[]) devuelve el UUID del aviso. Se llama dentro de la transacción de origen. Repetir una clave conserva el mensaje y sus destinatarios publicados. Se deduplican los destinatarios de una publicación. Las transiciones de reporte se publican por el evento de historial con estado anterior y nuevo distintos, con clave historial-reporte:<uuid>.

## Decisiones de negocio

El 01/12/2026 el responsable ratificó RF-049 (CU-24), RF-050 (CU-16) y RF-051 (CU-17) en la conversación de esta entrega. RF-052 (CU-18) conserva la ratificación previa descrita en la sección de reapertura.

- **RF-049.** El funcionario autorizado envía una solicitud de información con texto obligatorio por el buzón interno. Solo el ciudadano propietario puede responder, una vez por solicitud. Ambas acciones se registran en el historial y el reporte conserva su estado.
- **RF-050.** El funcionario autorizado cierra explícitamente desde `resuelto`, tras comprobar la atención y con todas las órdenes en estado terminal. El cierre registra historial y entrega al propietario un aviso `CIERRE` por el buzón. La finalización de actividades u órdenes es independiente del estado del reporte.
- **RF-051.** El ciudadano propietario de un reporte `cerrado` puede registrar una valoración satisfactoria o insatisfactoria, con comentario opcional. Se guarda una por ciudadano y reporte y se conserva tras la reapertura. La valoración mantiene el estado. Las valoraciones por ciclos quedan aplazadas.

### Resolución y cierre

La clasificación podía seleccionar estados del catálogo, pero carecía de un paso que comprobara la atención realizada. La finalización de órdenes solo registra el cambio de la orden. Se incorpora una acción del funcionario de `clasificado` a `resuelto`, distinta del cierre de `resuelto` a `cerrado`. En ambas el funcionario declara que verificó la atención. El servidor comprueba las órdenes en ambos pasos. `finalizada` y `cancelada` son estados terminales. Si el reporte carece de órdenes, sigue siendo obligatoria la verificación explícita. Se serializa la creación de órdenes y la transición sobre el reporte y se bloquea agregar órdenes a reportes resueltos o cerrados. Las transiciones protegidas se tramitan por las acciones explícitas de seguimiento o reapertura, según corresponda.

### API de seguimiento

Las rutas siguientes están bajo `/api/v1/reportes/{reporte_id}/seguimiento`. Acceden el propietario y el funcionario con sesión web verificada. Los textos obligatorios se recortan y admiten de 1 a 1000 caracteres. Los comentarios de valoración admiten hasta 1000 caracteres y los vacíos se guardan como nulos.

| Método y ruta | Contrato |
|---|---|
| `GET` | Devuelve `solicitudes_informacion`, `validacion` o `null`, `puede_solicitar_informacion`, `puede_confirmar_resolucion`, `puede_cerrar`, `puede_valorar` y `ordenes_pendientes`. |
| `POST /solicitudes-informacion` | El funcionario envía `id` (UUID generado por el cliente) y `texto`. Devuelve la solicitud con `id`, `texto`, `solicitada_en`, `respuesta` y `respondida_en`. El aviso es `SOLICITUD_INFORMACION` y llega al propietario. |
| `POST /solicitudes-informacion/{solicitud_id}/respuesta` | El propietario envía `texto`; devuelve la solicitud actualizada. |
| `POST /resolver`, `POST /cerrar` | El funcionario envía `verificada: true`; devuelve `estado_codigo`. |
| `POST /validacion` | El propietario envía `satisfactoria` y, opcionalmente, `comentario`. Devuelve `id`, `satisfactoria`, `comentario` y `creada_en`. |

El servidor valida la sesión, el rol y la pertenencia antes de permitir las operaciones. Devuelve `401` sin sesión válida, `403` sin autorización, `404` para un recurso inexistente en el contexto autorizado, `409` ante una regla de estado o un conflicto con un registro previo, y `422` si el cuerpo es inválido. Repetir una escritura ya registrada con el mismo contenido conserva su registro, historial y avisos. El historial usa `informacion_solicitada`, `informacion_respondida`, `resolucion_confirmada`, `reporte_cerrado` y `validacion_ciudadana`. Los registros y los avisos correspondientes se persisten juntos.

## Reapertura ratificada

El ciudadano propietario solicita la reapertura de un reporte cerrado con motivo obligatorio. Se permite una única solicitud pendiente por reporte. El funcionario autorizado por el canal web aprueba o rechaza con motivo obligatorio. La aprobación cambia cerrado a clasificado, conservando la clasificación, órdenes, actividades y evidencias previas. El rechazo conserva el estado. Ambas decisiones conservan el historial de estados y acciones. La solicitud en sí mantiene el reporte cerrado. La aprobación genera el aviso interno de transición por RF-048. Este flujo no habilita una valoración por ciclo.

- GET /api/v1/reportes/{reporte_id}/reaperturas devuelve items, puede_solicitar y puede_decidir. Solo el propietario y un funcionario con sesión web verificada pueden acceder. Se ordena por fecha de solicitud e ID descendentes. Los indicadores representan la disponibilidad según rol, estado cerrado y existencia de una solicitud pendiente.
- POST /api/v1/reportes/{reporte_id}/reaperturas recibe motivo (texto recortado de 1 a 1000 caracteres). Retorna 200 con la solicitud. Repetir el mismo motivo para la solicitud pendiente devuelve esa misma solicitud, sin crear otro historial. Un motivo distinto con otra solicitud pendiente o un reporte fuera de cerrado devuelve 409.
- PATCH /api/v1/reportes/{reporte_id}/reaperturas/{solicitud_id} recibe decision (APROBADA o RECHAZADA) y motivo (1–1000 caracteres recortados). Retorna 200 con la solicitud resuelta. Repetir la misma decisión, motivo y funcionario devuelve esa misma resolución, sin nuevos eventos. Cambiar una decisión registrada u operar sobre un reporte fuera de cerrado devuelve 409.
- Cada solicitud expone id, reporte_id, estado (PENDIENTE, APROBADA o RECHAZADA), motivo, solicitada_en, motivo_decision y decidida_en. Los dos últimos campos son nulos mientras está pendiente. Un reporte o solicitud inexistente devuelve 404. Un usuario autenticado sin rol o propiedad autorizados recibe 403 conforme a la API vigente de reportes.
- Tabla solicitudes_reapertura, con id, reporte_id, solicitada_por_id, motivo, solicitada_en, estado, decidida_por_id, motivo_decision y decidida_en. Se serializa mediante bloqueo de la fila del reporte antes de revisar la solicitud. Un índice único parcial protege la solicitud pendiente. Operaciones de historial reapertura_solicitada, reapertura_aprobada y reapertura_rechazada.
