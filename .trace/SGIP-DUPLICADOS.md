# Instrucción 06 · Detección y revisión de posibles duplicados

30/11/2026. Rama `entrega/duplicados` desde `develop`
`2cafe7856a37e0c83dc0a655d5585bf2ae7d6c1f`.
[Contrato](../docs/contrato-duplicados.md) · [Modelo corregido](../ref/SGIP_Diagrama_ER_Corregido.html) ·
[Atlas UIW-08](../ref/SGIP-Mockups.html)

## Fuentes y alcance

- RF-028 y RF-029, RN-01, RN-02 y RR-05. [Requerimientos específicos, edición 15/10/2026](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e)
- CU-23 conserva el flujo humano de duplicados. Su referencia histórica RF-027–028 se concilia con RF-028–029 vigentes. CU-06 conserva su alcance de IA, RF-030–036 frente a la referencia histórica RF-029–035. [Casos de uso, edición 15/10/2026](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8)
- Regla, candidato, snapshot y revisión según el modelo corregido. UIW-08 es la referencia del funcionario. [Modelo y pantallas, edición 09/11/2026](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)

RN-01 identifica al mismo ciudadano y exige categoría y zona informadas
e iguales, y menos de 60 segundos entre las fechas de registro. Se
reevalúa después de clasificar y reclasificar. Un pendiente que deja
de cumplir la regla sale de la bandeja y conserva su identificación. El
intervalo admite cero y excluye 60 segundos exactos. RR-05 reserva la
decisión al funcionario. RN-02 se cubre con comparación visual de las
fotografías disponibles por la API autenticada. Ambas decisiones
conservan los reportes, sus estados y sus evidencias.

## Implementación y verificación

| Tarea | Responsable | Resultado |
| --- | --- | --- |
| D06-01 | Base de datos | Migración 006, regla RN-01 y detecciones con par único, FK restrictivas y snapshot. Recupera candidatos de reportes ya clasificados y protege las decisiones al revertir. |
| D06-02/03 | Backend | Detección en la transacción de clasificación. API de funcionario web con autorización RF-002, revisión terminal, reintento idempotente y dos eventos de historial por decisión. |
| D06-04 | Frontend web | Bandeja UIW-08, filtros, comparación textual y fotográfica, motivo obligatorio y confirmación explícita. Reutiliza el cargador de evidencias de reportes. |
| D06-05 | Calidad y coordinación | Suite integrada, verificación de migración, concurrencia, rollback de auditoría y demostración con API y Storage reales. |

| Evidencia | Resultado en Windows |
| --- | --- |
| Regresión y aceptación de backend | `python -B -m pytest -q -p no:cacheprovider`, Python 3.13.17, PostgreSQL 16.16 desechable. Código 0, 66 aprobadas, 0 omitidas, 13 de duplicados y 53 de regresión. Un aviso de deprecación de Starlette y AnyIO. |
| Regla y permisos | Pruebas de mismo ciudadano, categoría y zona, casos nulos, diferencias de criterio, cero, 59.999999, 60 y más de 60 segundos. Verificadas clasificación tardía, reclasificación, rechazo por sesión, rol y canal, y pertenencia de la foto al reporte consultado. |
| Concurrencia y auditoría | Clasificaciones simultáneas generan un solo candidato. Revisiones incompatibles devuelven `200` y `409`. Un reintento idéntico conserva actor, motivo y fecha. Si una reclasificación invalida primero el par, la revisión devuelve `409`. Si la revisión gana, se conserva. Prueba adicional con fallo forzado del segundo evento devolvió `503` y revirtió decisión y eventos. |
| Migración y recuperación | Instalación 001–006, actualización desde 005 con 12 reportes ficticios y cuatro pares esperados, unicidad inversa, FK, reversión y reaplicación de pendientes, y protección de decisiones con SQLSTATE 55000. `pg_dump -Fc` y `pg_restore --exit-on-error` conservaron reporte, evidencia, historial y decisión. Bases de QA y respaldo temporal retirados. |
| Clientes y scripts | `npm run lint` y `npm run build` web, código 0. Móvil lint, `tsc --noEmit`, 14 pruebas y `expo install --check`, código 0. Scripts de entrega y respuestas de QA, 11 aprobadas. |
| Demostración real de UIW-08 | `validar-e2e.ps1` en la carpeta local de validación, código 0. Edge, Vite, FastAPI sobre HTTPS y PostgreSQL desechable. Cuatro reportes ficticios creados por API y clasificados desde la interfaz. UIW-08 detectó dos candidatos, mostró dos fotos del bucket privado y permitió confirmar un par y descartar otro. Los cuatro eventos se verificaron en PostgreSQL. Solo se retiraron las dos imágenes de prueba y la base desechable. Las capturas locales son `uiw-08-comparacion.png` y `uiw-08-decision.png`. |
| Errores de interfaz | Prueba Edge con respuestas controladas. Cubre carga, recuperación ante `503`, falta de foto, justificación obligatoria, cancelación, refresco ante `409` y acceso denegado con `401`. |

La comprobación de canal operativo sigue pendiente en D15. Se usó la
prueba de canal web de QA sin incluirla en el frontend. D06 se verificó
en web. La migración 006 se probó en bases desechables. La ficha histórica
de Casos de uso conservó sus referencias por el límite de bloques de
Notion. La conciliación se dejó en el contrato y en la trazabilidad de
Seguridad y Base del Sistema.

## Revisión final

Se reutilizaron las evidencias de aceptación de la entrega. Se ejecutó
solo el caso parametrizado de RN-01 con 59 segundos exactos para
complementar los casos ya aprobados de 59.999999 y 60 segundos exactos.
Resultado en PostgreSQL desechable: 1 prueba aprobada, código 0, y base
retirada. A 59 segundos se genera un candidato y a 60 segundos exactos
queda fuera de la regla.

El contrato especifica el alcance visual de RN-02 y describe cómo
reutilizar la detección en la futura confirmación de una clasificación
asistida por Gemini. Esta revisión final modifica documentación.
