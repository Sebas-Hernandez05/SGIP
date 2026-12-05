# SGIP-REPORTES — Instrucción 05 (RF-020 a RF-027 y RF-053)

- **Rama**: `entrega/reportes`
- **Base de la entrega**: `develop` (`bc6807b`)
- **Fecha**: 2026-11-29
- **Integración**: [PR #12](https://github.com/Sebas-Hernandez05/SGIP/pull/12) en `develop` (`265326d380610de36ba6cc0f152af8d139657a70`).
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
   - Cliente privado [storage.py](../backend/app/core/storage.py) ejecutado únicamente en el backend (`SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_STORAGE_BUCKET`).
   - Registro ciudadano web/móvil (`POST /api/v1/reportes`) con soporte de fotografía opcional y reporte con solo fotografía, validación MIME/tamaño contra `tipos_evidencia`, código único `REP-YYYY-NNNNNN` y clasificación inicial pendiente.
   - Consulta propia (`GET /mios`), detalle (`GET /{id}`), descarga autenticada de evidencias (`GET /{id}/evidencias/{evidencia_id}`), comentarios (`POST /{id}/comentarios`), y gestión/clasificación manual de funcionario web (`GET /`, `GET /catalogos`, `PATCH /{id}/clasificacion`).
   - Rechazo `403` para reportes ajenos y canales no autorizados.
3. **Web (`UIW-03`–`06`) y Móvil (`UIM-02`–`04`)**:
   - [Reportes.tsx](../web/src/Reportes.tsx) para ciudadano y funcionario, más correcciones visuales menores en parametrización (`width: 100%` en `.accounts-table` y singular `1 miembro`).
   - [reportes.tsx](../mobile/src/app/reportes.tsx) en Expo Router con `expo-location` y `expo-image-picker`. El desarrollo inicial usó SDK 57. La base integrada usa Expo SDK 58, incorporado mediante el [PR #13](https://github.com/Sebas-Hernandez05/SGIP/pull/13).

## Evidencias por entorno

| Entorno | Evidencia |
| --- | --- |
| macOS e iPhone | El traspaso reporta Supabase Storage con el bucket privado `sgip-evidencias` y sincronización bidireccional web–iPhone con TLS temporal. El [registro del SDK 58](SGIP-SDK58.md) documenta Expo Doctor 20/20 y exportaciones satisfactorias para Android e iOS. |
| GitHub Actions | El [CI posterior al merge del PR #12](https://github.com/Sebas-Hernandez05/SGIP/actions/runs/46337245005) concluyó satisfactoriamente en `265326d380610de36ba6cc0f152af8d139657a70`. Pasaron los trabajos de backend y scripts, web y móvil. |
| Windows | La [instrucción 05.1](SGIP-ENTORNO-WINDOWS-051.md) comprobó ingreso y consulta de reportes con TLS, el bucket privado de Supabase, la carga y descarga de una imagen ficticia mediante FastAPI y los rechazos de acceso. Se retiraron los datos creados para esa prueba. |

## Comprobaciones físicas pendientes

- En una sesión de QA controlada, verificar los avisos al denegar permisos de cámara, galería y geolocalización, y la selección de fotografías desde galería.
- La prueba física de reportes en Android se mantiene pendiente para cuando se necesite. La exportación Android corresponde a la verificación de compilación.
