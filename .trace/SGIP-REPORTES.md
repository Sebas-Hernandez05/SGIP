# SGIP-REPORTES — Instrucción 05 (RF-020 a RF-027 y RF-053)

- **Rama**: `entrega/reportes`
- **Base**: `develop` (`bc6807b`)
- **Fecha**: 2026-11-29
- **Fuentes oficiales**:
  - [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e) (`RF-020`–`RF-027`, `RF-053`)
  - [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8) (`CU-03`, `CU-04`, `CU-05`)
  - [Modelos y Diagramas](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a) (`UIW-03`–`06`, `UIM-02`–`04`)
  - [Contrato de reportes](../docs/contrato-reportes.md)

## Alcance implementado

1. **Base de datos (`005_reportes.up.sql` / `.down.sql`)**:
   - `seq_reportes_codigo`, `reportes`, `evidencias`, `reporte_comentarios`, `reporte_historial`.
   - Conserva `001`–`004`, cuentas, sesiones, parametrización y auditorías previas.
2. **Backend y Supabase Storage (`FastAPI`)**:
   - Cliente privado [storage.py](../backend/app/core/storage.py) ejecutado únicamente en el backend (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET`).
   - Registro ciudadano web/móvil (`POST /api/v1/reportes`) con soporte de fotografía opcional y reporte con solo fotografía, validación MIME/tamaño contra `tipos_evidencia`, código único `REP-YYYY-NNNNNN` y clasificación inicial pendiente.
   - Consulta propia (`GET /mios`), detalle (`GET /{id}`), descarga autenticada de evidencias (`GET /{id}/evidencias/{evidencia_id}`), comentarios (`POST /{id}/comentarios`), y gestión/clasificación manual de funcionario web (`GET /`, `GET /catalogos`, `PATCH /{id}/clasificacion`).
   - Rechazo `403` para reportes ajenos y canales no autorizados.
3. **Web (`UIW-03`–`06`) y Móvil (`UIM-02`–`04`)**:
   - [Reportes.tsx](../web/src/Reportes.tsx) para ciudadano y funcionario, más correcciones visuales menores en parametrización (`width: 100%` en `.accounts-table` y singular `1 miembro`).
   - [reportes.tsx](../mobile/src/app/reportes.tsx) en Expo Router con `expo-location` y `expo-image-picker` (SDK 57).

## Pendientes para cierre final

- Prueba E2E con bucket privado real de Supabase Storage (requiere credenciales de proyecto de prueba del responsable).
- Prueba física Android en dispositivo cuando esté conectado por ADB.
