# Modelo de Base de Datos y Diccionario de Datos · SGIP (`001`–`013`)

Base de datos PostgreSQL 16 (`37` tablas de aplicación + tabla de control `esquema_migraciones`), gestionada mediante [scripts/migrar_bd.py](../scripts/migrar_bd.py).

## 1. Diagrama Entidad-Relación Simplificado por Dominio
```mermaid
erDiagram
  ciudadanos ||--o{ sesiones_usuario : posee
  ciudadanos ||--o{ dispositivos_moviles_atestados : registra
  dispositivos_moviles_atestados ||--o{ sesiones_usuario : vincula
  ciudadanos ||--o{ reportes : crea
  reportes ||--o{ evidencias : adjunta
  reportes ||--o{ reporte_historial : registra
  reportes ||--o{ detecciones_duplicado : origina
  reportes ||--o{ ejecuciones_ia : analiza
  ejecuciones_ia ||--o{ recomendaciones_ia : genera
  reportes ||--o{ ordenes_trabajo : origina
  cuadrillas ||--o{ ordenes_trabajo : atiende
  ordenes_trabajo ||--o{ actividades_orden : contiene
  actividades_orden ||--o{ pausas_actividad : pausa
  reportes ||--o{ notificaciones : genera
  notificaciones ||--o{ notificacion_destinatarios : entrega
```

## 2. Diccionario de Tablas por Migración

| Migración | Tablas | Propósito principal y llaves clave |
| --- | --- | --- |
| `001_ciudadanos` | `ciudadanos`, `auditoria_ciudadanos` | Cuentas (`id`, `nombre`, `correo` único, `password_hash` scrypt, `rol`, `estado`) y auditoría de altas/cambios. |
| `002_sesiones_usuario` | `sesiones_usuario` | Sesión única activa por cuenta (`token_hash`, `canal`, `expira_en`, `ultima_actividad_en`, `revocada_en`, índice único parcial `sesiones_usuario_abierta_idx`). |
| `003_gestion_cuentas` | `auditoria_cuentas` | Trazabilidad administrativa (`cuenta_id`, `actor_id`, `operacion`, `fecha`). |
| `004_parametrizacion` | `categorias`, `prioridades`, `zonas`, `estados_sistema`, `acuerdos_atencion`, `tipos_evidencia`, `areas_responsables`, `capacidades`, `cuadrillas`, `cuadrilla_capacidades`, `cuadrilla_miembros`, `auditoria_parametrizacion` | Catálogos maestros, SLAs (`tiempo_respuesta_horas`, `tiempo_resolucion_horas`), límites de evidencia (`mime_permitidos`, `tamano_max_mb`), cuadrillas y su auditoría. |
| `005_reportes` | `reportes`, `evidencias`, `reporte_comentarios`, `reporte_historial` | Reportes urbanos (`codigo`, `ubicacion_texto`, `latitud`, `longitud`, `estado_codigo`), objetos en Supabase Storage (`bucket`, `object_path`, `mime_type`, `tamano_bytes`), comentarios e historial transaccional. |
| `006_duplicados` | `reglas_duplicado`, `detecciones_duplicado` | Regla `RN-01` (`ventana_segundos = 60`, mismo ciudadano/categoría/zona) y candidatos revisados manualmente (`RR-05`). |
| `007_clasificacion_ia` | `ejecuciones_ia`, `recomendaciones_ia` | Bitácora de llamadas a Gemini (`datos_enviados`, `instruccion_principal`, `respuesta_original`) y sugerencias `PENDIENTE`/`ACEPTADA`/`MODIFICADA`/`RECHAZADA` (`RR-01`, `RR-02`). |
| `008_ordenes_trabajo` | `ordenes_trabajo`, `orden_capacidades`, `actividades_orden`, `historial_orden` | Órdenes ligadas a reporte (`RR-06`), capacidades requeridas (`RR-07`), actividades y trazabilidad de estados. |
| `009_operacion_cuadrillas` | `pausas_actividad` (+ extensión `evidencias`) | Pausas/reanudaciones de campo sin solapamiento y evidencias `antes`, `durante` y `despues` por actividad. |
| `010_seguimiento_comunicaciones` | `notificaciones`, `notificacion_destinatarios`, `solicitudes_reapertura`, `solicitudes_informacion`, `validaciones_ciudadanas` | Buzón interno de avisos, solicitudes/respuestas de información, valoración ciudadana única y reaperturas. |
| `011_indicadores_vencimientos` | Índices y soporte de vencimientos | Consultas agregadas de indicadores (`RF-054`–`RF-058`) e idempotencia por `evento_clave` (`RF-059`). |
| `012_evidencias_idempotencia` | Columnas `idempotencia_clave` e `idempotencia_hash` en `evidencias` | Unicidad `(actividad_id, subido_por, idempotencia_clave)` y huella de carga para reintentos seguros ante pérdida de respuesta HTTP. |
| `013_atestacion_movil` | `desafios_atestacion_movil`, `dispositivos_moviles_atestados`, `solicitudes_movil_no_repeticion` (+ `sesiones_usuario.dispositivo_atestado_id`) | Desafíos de 60 s, claves públicas Android TEE/StrongBox verificadas, binding dispositivo-sesión, anti-replay de nonces y revocación. |
| Control | `esquema_migraciones` | Registro ordenado e idempotente de migraciones aplicadas (`scripts/migrar_bd.py`). |
