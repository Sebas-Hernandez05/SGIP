# Detección y revisión de duplicados

RF-028 y RF-029, RN-01, RN-02 y RR-05.
[Requerimientos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e) ·
[Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8) ·
[Modelo 5.3 y UIW-08](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)

## Detección y revisión

CU-23 corresponde a RF-028 y RF-029. CU-06 corresponde a RF-030 a RF-036
y conserva su alcance de IA. RN-01 genera un candidato si ambos reportes
tienen el mismo ciudadano, categoría y zona, y sus fechas de registro
difieren menos de 60 segundos. La igualdad admite diferencia cero.
Categoría y zona deben estar informadas en ambos reportes. Los tiempos de
creación conservan su precisión y se mantienen al clasificar.

La clasificación manual reevalúa el reporte en la misma transacción. La
migración concilia los reportes ya clasificados. El más antiguo por
`(creado_en, id)` figura como posible original y el par se registra una sola
vez. Las clasificaciones y revisiones se serializan por ciudadano. Una
reclasificación retira de la bandeja al candidato pendiente que deja de
cumplir la regla. Si vuelve a cumplirla, reaparece el mismo candidato.
Las decisiones humanas son terminales y conservan la regla aplicada.

RN-02 permite que el funcionario compare visualmente las fotografías
disponibles. Cada imagen se obtiene por el endpoint autenticado del
reporte al que pertenece. La identificación automatizada, por hash o
similitud visual, queda sujeta a una decisión posterior sobre método y
criterios. El candidato se genera exclusivamente con RN-01. RR-05 exige
la confirmación expresa del funcionario. Confirmar o descartar solo cambia
el candidato y agrega historial a los dos reportes, conservando estado,
referencias y evidencias.

## Integración futura con Gemini

En la instrucción 07, cuando un funcionario autorizado confirme una
clasificación recomendada o ajustada, la operación del backend deberá
reutilizar el mismo flujo de clasificación y detección. En una transacción,
adquirir el bloqueo existente por ciudadano, persistir la clasificación
confirmada y su auditoría, y llamar a
`DuplicadosRepository.reconcile_report` para el mismo reporte.
`ReportesService.classify` es la referencia del flujo actual.

La generación o el rechazo de una recomendación no altera la clasificación
ni dispara la reevaluación. Un fallo al guardar la confirmación o al
reevaluar debe revertir esos cambios juntos. Se mantienen el intervalo de
RN-01, la condición de categoría y zona informadas, la unicidad del par y
la decisión humana de RR-05.

## Datos

La migración `006_duplicados` incorpora `reglas_duplicado`, con el criterio
combinado RN-01 fijo en esta entrega, y `detecciones_duplicado`. La vista
`coincidencias_duplicados_rn01` es la fuente común de coincidencias para
migración y reevaluación. Devuelve `reporte_id`, `reporte_original_id`,
`regla_id`, `diferencia_segundos` exacta y `regla_aplicada` JSONB.
La detección guarda esas columnas, `id`, `detectado_en`,
`estado_revision` (`pendiente`, `confirmada`, `descartada`), `vigente`,
`revisado_por_id`, `revisado_en` y `observacion_revision`. El criterio
es `ventana_mismo_usuario` y las tres coincidencias son verdaderas. El
snapshot identifica la regla y la categoría y zona que coincidieron.
Las operaciones de historial son `duplicidad_confirmada` y
`duplicidad_descartada`, con ID del candidato, ID del otro reporte y
justificación. La reversión protege el historial de decisiones.

## HTTP

Todas las rutas bajo `/api/v1/duplicados` usan el transporte RF-002 y
requieren un funcionario activo en canal web. Se conserva D15 y la prueba
de canal de servidor en QA. Las respuestas usan `Cache-Control: no-store`.

| Operación | Contrato |
| --- | --- |
| `GET /api/v1/duplicados` | `200` con `{items, hay_mas}`. `estado` admite `pendiente` (por defecto), `confirmada` y `descartada`. Solo se muestran los pendientes vigentes. `limite` de 1 a 100, por defecto 50. `desplazamiento` entero no negativo, por defecto 0. Orden descendente por `detectado_en, id`. |
| `GET /api/v1/duplicados/{id}` | `200` con el candidato, ubicación, categoría, zona, fechas, descripción y evidencias de sus dos reportes. |
| `PATCH /api/v1/duplicados/{id}/revision` | JSON `{decision, justificacion}`. Decisión `confirmada` o `descartada`, justificación recortada de 1 a 1000 caracteres. `200` con el detalle actualizado. El reintento idéntico del mismo funcionario devuelve la primera decisión. |

El candidato incluye `id`, `estado_revision`, `vigente`, `detectado_en`,
`diferencia_segundos` (número), `reporte`, `reporte_original` y
`revision`. En listados cada reporte contiene `id` y `codigo`.
En detalle añaden `ubicacion_texto`, `latitud`, `longitud`,
`categoria_nombre`, `zona_nombre`, `descripcion`, `creado_en` y
`evidencias` con `id`, `nombre_archivo`, `mime_type`. La revisión
es `null` o `{funcionario_id, funcionario_nombre, fecha, justificacion}`.
El estado y la fecha de detección se exponen incluso si un pendiente dejó
de cumplir la regla. Las fotos se obtienen por
`GET /api/v1/reportes/{reporte_id}/evidencias/{evidencia_id}`.

`401` corresponde a sesión ausente o inválida, `403` a falta de rol o
canal, `404` a candidato inexistente, `409` a candidato obsoleto o ya
resuelto con una decisión distinta del reintento original, `422` a
entrada inválida y `503` a indisponibilidad. Ante `409`, UIW-08
actualiza el candidato y muestra el resultado vigente.
