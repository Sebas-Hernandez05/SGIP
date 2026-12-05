# Reportes ciudadanos y gestión manual · contrato de implementación

Cubre **RF-020 a RF-027** y **RF-053** ([Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e), [CU-03, CU-04, CU-05](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8), [UIW-03–06 y UIM-02–04](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)).

## Seguridad y reglas de negocio

- Consumen exclusivamente la API central (`/api/v1/reportes`) con sesión válida de RF-002 (`web` por cookie o `movil` por Bearer token en `ciudadano`; exclusivamente `web` para `funcionario`).
- **Propiedad del recurso**: un `ciudadano` solo puede consultar, comentar y descargar evidencias de sus propios reportes (`403` si pertenece a otro ciudadano). Un `funcionario` web activo puede listar, consultar, comentar y clasificar manualmente cualquier reporte.
- **Clasificación pendiente**: al crearse un reporte, `categoria_id`, `prioridad_id` y `zona_id` quedan en `NULL` (`clasificacion_pendiente: true`, estado inicial `recibido`).
- **Solo fotografía**: si no se adjunta fotografía, `descripcion` es obligatoria (10–2000 caracteres). Si se adjunta una fotografía válida, `descripcion` puede omitirse o ser breve (0–2000 caracteres).
- **Evidencias (Supabase Storage privado)**: solo el backend accede a Supabase Storage mediante `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` y `SUPABASE_STORAGE_BUCKET`. Los tipos MIME y tamaño máximo se validan contra los `tipos_evidencia` activos de parametrización (o política base segura `image/jpeg,image/png`, `10 MB` si no hay registros configurados).

## Endpoints REST (`/api/v1/reportes`)

| Método y ruta | Actor | Descripción |
| --- | --- | --- |
| `POST /` | `ciudadano` (web/móvil) | `multipart/form-data` (`ubicacion_texto`, `latitud?`, `longitud?`, `descripcion?`, `foto?`). Crea reporte, sube foto si existe, registra historial y devuelve `201`. |
| `GET /mios` | `ciudadano` (web/móvil) | Lista los reportes del ciudadano autenticado. |
| `GET /catalogos` | `funcionario` (web) | Devuelve categorías, prioridades, zonas y estados activos para clasificación manual. |
| `GET /` | `funcionario` (web) | Lista reportes con filtros opcionales (`estado`, `solo_pendientes`). |
| `GET /{reporte_id}` | `ciudadano` (propietario) o `funcionario` (web) | Detalle completo con evidencias, comentarios e historial cronológico. |
| `POST /{reporte_id}/comentarios` | `ciudadano` (propietario) o `funcionario` (web) | Agrega comentario y registra evento en `reporte_historial`. |
| `PATCH /{reporte_id}/clasificacion` | `funcionario` (web) | Asigna `categoria_id`, `prioridad_id?`, `zona_id?`, `estado?` y `nota?`, registrando trazabilidad en `reporte_historial`. |
| `GET /{reporte_id}/evidencias/{evidencia_id}` | `ciudadano` (propietario) o `funcionario` (web) | Descarga autenticada desde Supabase Storage privado (`Cache-Control: no-store`). |
