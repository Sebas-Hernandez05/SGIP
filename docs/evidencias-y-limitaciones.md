# Evidencias, Resultados de Pruebas y Limitaciones Conocidas · SGIP

## 1. Evidencias de pruebas ejecutadas
- **Pruebas unitarias e integración ejecutadas en worktree `entrega/documentacion-qa` (`0c29c95`):**
  - `backend` (`pytest -q` contra PostgreSQL 16.16 desechable): **`103 passed`** (`155.80 s`).
  - `scripts/tests` (`unittest discover`): **`14` pruebas `OK`** (`31.75 s`, incluye migraciones `001`–`013` y validación TLS).
  - `web` (`node --test tests/bff.test.mjs`): **`2/2` pruebas `OK`**.
  - `mobile` (`node --test tests\*.test.mjs`): **`16/16` pruebas `OK`**.
  - Registro detallado en `.trace/SGIP-DOCUMENTACION-QA.md`.
- **Auditoría de vulnerabilidades (13.2.1):**
  - `backend/.venv` (incluyendo `cryptography==51.0.0`): **`0` vulnerabilidades OSV**.
  - `web` (`npm audit --omit=dev`): **`0` vulnerabilidades**.
  - `mobile` (`npm audit --omit=dev`): **`0` críticas / `0` altas** (`3` moderadas transitivas en `minimatch` vía `@expo/fingerprint` → `expo`).
- **Verificación física previa en Moto Edge 60 Fusion (`APP_ENV=production` local sobre USB `adb reverse`, 13.2.1):**
  - Atestación Android Keystore `TEE` (`nivel_seguridad = 1`, `VERIFIED`, `deviceLocked = true`), PoP ECDSA P-256, rechazo `403` de `funcionario` en móvil, admisión de `ciudadano` y `cuadrilla`, rechazo `403` de `X-SGIP-QA-Canal` y revocación administrativa (`204`).

## 2. Aceptación física de producción

El Moto Edge 60 Fusion probó la APK firmada sobre la URL HTTPS de Render mediante Wi-Fi, sin USB, `adb reverse`, Metro, Expo Go ni servidores locales. El [acta de aceptación](../.trace/ACEPTACION-PRODUCCION-13.3.2.md) registra PA-03 y PA-04. La prueba histórica local permanece en la sección anterior.

## 3. Limitaciones conocidas del sistema (Alcance `v1.0.0`)
1. **Exclusión de iOS:** la versión `v1.0.0` soporta únicamente **Web** y **Android (APK propio firmado)**.
2. **Infraestructura académica gratuita:** Render Free suspende el servicio tras `15 min` sin tráfico (en la medición de producción, recuperación tras `32,281 s` y tres HTTP 503) y cuenta con `512 MB` RAM; el cron `schedule` de GitHub Actions puede presentar retrasos de `5–30+ min` en horas pico UTC; Supabase Free pausa proyectos tras `7 días` sin actividad (`evaluar-vencimientos.yml` mitiga esto).
3. **Disponibilidad (`RNF-08`):** el SLA del `99 %` no es comprobable mediante pruebas locales ni garantizable sobre planes gratuitos sin redundancia.
4. **Capacidades diferidas por decisión ratificada:** administración móvil (`UIM-10`, excluida en `v1.0.0`), detección automática de duplicados por visión por computador/hash perceptual (`RN-02`, comparación visual humana), correo electrónico SMTP/push externo (buzón interno en app), y `Play Integrity` / `App Store` (distribución directa por APK firmado `$0`).
