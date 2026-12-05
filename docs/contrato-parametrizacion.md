# Parametrización y cuadrillas operativas · contrato de implementación

Cubre **RF-006 a RF-015** y **RF-019** ([Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e), [CU-07 y CU-08](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8), [UIW-10](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)).

## Seguridad y autorización

- Todas las rutas están bajo `/api/v1/administracion/parametrizacion`.
- Requieren sesión válida de RF-002 en canal `web` (`X-SGIP-Canal: web` + cookie `sgip_sesion`), origen web autorizado en `CORS_ORIGINS` / `SGIP_QA_ADMIN_ORIGIN` y rol `administrador` activo verificado dentro de la transacción.
- Todas las respuestas conservan `Cache-Control: no-store`.
- No existe eliminación física (`DELETE`); los catálogos y cuadrillas usan activación/desactivación (`activo: true | false`) y preservan referencias históricas.
- Las cuentas de cuadrilla (`ciudadanos` con `rol = 'cuadrilla'`) se mantienen separadas de las entidades operativas `cuadrillas`.

## Esquema de base de datos (Migración `004_parametrizacion`)

1. `categorias`: `id`, `nombre` (único normalizado), `descripcion`, `activo`, `creado_en`, `actualizado_en`.
2. `prioridades`: `id`, `nombre` (único normalizado), `nivel` (`INTEGER > 0`, único), `descripcion`, `activo`, `creado_en`, `actualizado_en`.
3. `zonas`: `id`, `nombre` (único normalizado), `cobertura`, `activo`, `creado_en`, `actualizado_en`.
4. `estados_sistema`: `id`, `entidad` (`reporte | orden | actividad`), `codigo` (único por entidad normalizado), `nombre`, `descripcion`, `es_inicial`, `es_final`, `activo`, `creado_en`, `actualizado_en`.
5. `acuerdos_atencion`: `id`, `nombre` (único normalizado), `categoria_id` (`NULL` o FK `categorias`), `prioridad_id` (FK `prioridades`), `tiempo_respuesta_horas` (`> 0`), `tiempo_resolucion_horas` (`>= tiempo_respuesta_horas`), `activo`, `creado_en`, `actualizado_en`, unicidad por `(categoria_id, prioridad_id)` incluyendo caso `categoria_id IS NULL`.
6. `tipos_evidencia`: `id`, `nombre` (único normalizado), `descripcion`, `mime_permitidos`, `tamano_max_mb` (`1..50`), `activo`, `creado_en`, `actualizado_en`.
7. `areas_responsables`: `id`, `nombre` (único normalizado), `descripcion`, `activo`, `creado_en`, `actualizado_en`.
8. `capacidades`: `id`, `nombre` (único normalizado), `especialidad`, `activo`, `creado_en`, `actualizado_en`.
9. `cuadrillas`: `id`, `nombre` (único normalizado), `area_responsable_id` (FK `areas_responsables`), `zona_id` (FK `zonas`), `activo`, `creado_en`, `actualizado_en`.
10. `cuadrilla_capacidades`: `(cuadrilla_id, capacidad_id)` PK compuesta.
11. `cuadrilla_miembros`: `(cuadrilla_id, usuario_id)` PK compuesta, `es_lider`, `asignado_en`. Solo usuarios con `rol = 'cuadrilla'` y `estado = 'activo'` al asociar.
12. `auditoria_parametrizacion`: `id`, `entidad`, `registro_id`, `actor_id` (FK `ciudadanos`), `operacion` (`alta | edicion | activacion | desactivacion | asociacion`), `detalle` (`JSONB`), `fecha`.

## Endpoints REST (`/api/v1/administracion/parametrizacion`)

- **Catálogos simples y específicos** (`categorias`, `prioridades`, `zonas`, `estados`, `acuerdos`, `tipos-evidencia`, `areas-responsables`, `capacidades`):
  - `GET /<recurso>` -> `{ "items": [...] }` (opcional `?solo_activos=true`)
  - `POST /<recurso>` -> `201` con el registro creado
  - `PATCH /<recurso>/{id}` -> `200` con el registro actualizado
  - `PATCH /<recurso>/{id}/estado` (`{"activo": bool}`) -> `200` con el registro resultante
- **Cuadrillas operativas (`cuadrillas`)**:
  - `GET /cuadrillas` -> `{ "items": [...] }` (incluye `area_responsable`, `zona`, `capacidades[]`, `miembros[]`)
  - `GET /cuadrillas/miembros-disponibles` -> `{ "items": [...] }` (cuentas con `rol = 'cuadrilla'` y `estado = 'activo'`)
  - `POST /cuadrillas` -> `201` (crea cuadrilla con `area_responsable_id`, `zona_id`, `capacidad_ids[]`, `miembro_ids[]`)
  - `PATCH /cuadrillas/{id}` -> `200` (actualiza nombre, área, zona, capacidades y/o miembros)
  - `PATCH /cuadrillas/{id}/estado` (`{"activo": bool}`) -> `200`
- **Errores**: `401` (sesión inválida/expirada/inactiva), `403` (sin permiso/canal/origen), `404` (registro o referencia inexistente), `409` (unicidad duplicada), `422` (validación sin eco de valores), `503` (BD no disponible).
