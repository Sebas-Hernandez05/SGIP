# SGIP-PARAMETRIZACION — Instrucción 04 (RF-006 a RF-015 y RF-019)

- **Rama**: `entrega/parametrizacion`
- **Base**: `develop` (`3aa3fb4`)
- **Fecha**: 2026-11-29
- **Fuentes oficiales**:
  - [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e) (`RF-006`–`RF-015`, `RF-019`)
  - [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8) (`CU-07`, `CU-08`)
  - [Modelos y Diagramas](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a) (`UIW-10`)
  - [Contrato de parametrización](../docs/contrato-parametrizacion.md)

## Alcance implementado

1. **Base de datos (`004_parametrizacion.up.sql` / `.down.sql`)**:
   - `categorias`, `prioridades`, `zonas`, `estados_sistema`, `acuerdos_atencion`, `tipos_evidencia`, `areas_responsables`, `capacidades`, `cuadrillas`, `cuadrilla_capacidades`, `cuadrilla_miembros`, `auditoria_parametrizacion`.
   - Conserva íntegras las migraciones `001`–`003`, cuentas, sesiones y auditorías previas.
2. **Backend (`/api/v1/administracion/parametrizacion`)**:
   - Separación en `schemas/`, `repositories/`, `services/` y `controllers/`.
   - Autorización por sesión RF-002 web (`administrador` activo + canal `web` + origen autorizado + verificación transaccional) y `Cache-Control: no-store`.
   - Separación estricta entre cuentas de rol `cuadrilla` y entidades operativas `cuadrillas` (`area_responsable`, `zona`, `capacidades`, `miembros` con validación de rol/estado).
   - Auditoría transaccional en `auditoria_parametrizacion` con rollback ante fallo.
3. **Frontend Web (`UIW-10`)**:
   - `Parametrizacion.tsx`, `Parametrizacion.css`, `parametrizacionApi.ts` e integración de navegación con `Accounts.tsx` y `App.tsx`, conservando la identidad visual de `ref/SGIP-Mockups.html`.
   - Sin administración móvil (`UIM-10` pendiente), sin eliminación física ni reasignación de roles.

## Evidencias de verificación

- `pytest` backend con PostgreSQL 16 real (`sgip_pruebas`): **50 passed** (incluye 6 pruebas nuevas de migración `004`, seguridad, catálogos, cuadrillas, rollback de auditoría y `404`).
- `scripts/tests/test_entrega.py` y `test_qa_rf001_respuestas.py`: **6 OK** y **5 OK**.
- Web `oxlint` (`0` warnings/errors) y `vite build` OK.
- Móvil `expo lint`, `tsc --noEmit` y `node --test`: **11/11 passed**.
