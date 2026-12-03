# Aceptación Física en Producción (`13.3.2`) · SGIP `v1.0.0`

03/12/2026. Rama `entrega/aceptacion-produccion` sobre `4baebb6b1a9a1e53562208d04566265147ce275e`. Entorno evaluado: `https://sgip-web-api.onrender.com/` + Supabase producción (`001`–`013`, `verify-full`).

## 1. APK definitiva verificada
- **Archivo (fuera de Git):** `SGIP-entorno/privado/sgip-pereira-v1.0.0-release.apk`
- **Paquete / Versión:** `com.sgip.pereira.movil` · `v1.0.0`
- **Tamaño:** `101,599,433` bytes
- **SHA-256 del APK:** `41E57E6340DE500E40F55EBEAE34F849B5F95D8D69B0038EF3CE4DB3053BC02D`
- **Certificado de firma (`sgip-release.jks` fuera de Git):** `CN=SGIP Pereira, OU=SGIP, O=SGIP Academico, C=CO` · SHA-256 `540a6faca4e04ee2f1dd88a2be3def9d1d8dd918cb296d9efea594f9e1fd1ac8`
- **Verificación de bundle:** apunta a `https://sgip-web-api.onrender.com` (`127.0.0.1:18000` = `0`, `supabase` = `0`, `AIza` = `0`).
- **Instalación en Android:** habilitar orígenes desconocidos (o ejecutar `adb install -r sgip-pereira-v1.0.0-release.apk` y retirar el cable USB; funciona de forma autónoma sin Metro ni Expo Go). *Nota física: la prueba en Moto Edge 60 Fusion se ejecutó por Wi-Fi del teléfono (sin datos móviles activos en la línea) y sin USB/`adb reverse`.*

## 2. Resultados `PA-03` y `PA-04` en producción (`4baebb6`)
- **Compatibilidad del verificador D15 endurecido (`4baebb6`):** aprobado en vivo contra `https://sgip-web-api.onrender.com` con la cadena real TEE (`nivel_seguridad=1`) del Moto Edge 60 Fusion.
- **`PA-03` (Seguridad móvil):**
  - `ciudadano` (`ciudadano.prod.qa@example.com`): registro (`201`), atestación TEE y login móvil (`201`).
  - `funcionario` en Android: rechazado (`403` → *"Tu cuenta no tiene acceso desde esta aplicación."*).
  - `cuadrilla` en Android: login (`201`) y rechazada en Web BFF (`403`); cliente móvil sin atestación rechazado (`403`).
  - Revocación de dispositivo activo (`7f49f424-9179-49cd-b5be-7ef8987159e3`) desde Web Admin (`204 No Content`): al pulsar **Actualizar** en la APK, la sesión fue rechazada inmediatamente (`"Tu sesión expiró. Ingresa nuevamente."`) sin crear ninguna nueva sesión automática (`clearAttestedDevice()` únicamente limpia almacenamiento local ante `403`).
- **`PA-04` (Flujo funcional extremo a extremo):**
  - Reporte `REP-2026-000008` creado desde Android con GPS (coordenadas verificadas y anonimizadas para entrega) y foto (`1,263,828` B descargada `200` en Web BFF).
  - Clasificación real con **Gemini** (`201`, `Alumbrado público PA`, `Normal PA`, confianza `0.95`) y aprobación humana (`200 ACEPTADA clasificado`).
  - Orden `ORD-000004` (`201 asignada` a `Cuadrilla Alumbrado PA`), aceptada en Android, actividad iniciada, `1` pausa/reanudación, **`3` evidencias** (`antes`: `963,166` B, `durante`: `120,176` B, `despues`: `34,603` B, descargadas `200` en Web BFF) y finalizada.
  - Resolución (`200 resuelto`), cierre (`200 cerrado`), indicadores (`total_reportes: 1`, `reportes_cerrados: 1`), `3` notificaciones ciudadanas (`200`), valoración (`200`, `satisfactoria: true`), solicitud de reapertura (`200`) y decisión (`200 RECHAZADA`).
- **`RNF-09` (medición puntual en producción) y `RNF-08`:** `/indicadores` `1.14 s` (`<= 10 s`), reapertura `0.98 s`, `/reportes` `2.22 s`, `/salud` primer hit `4.71 s` y cold start inicial `> 15 s` (`30–60 s` en Render Free). `RNF-08` (99 %) permanece **pendiente** por plan gratuito.

## 3. Regresiones y limpieza de credenciales
- **`4baebb6` en Windows:** `backend` `109 passed`, `web` `5/5`, `mobile` `16/16`.
- **`SGIP-supervisor-windows.patch` en copia desechable de `4baebb6` (Python `3.13.17`):** **`22/22` pruebas de `scripts/tests` `OK`** (`32.231 s`, código `0`, incluidas las `3/3` de `test_iniciar_render.py`).
- **Retirada de claves antiguas:** eliminadas `SUPABASE_SECRET_KEY` y `GEMINI_API_KEY` de `SGIP-entorno-windows-051/backend/.env`, conservando únicamente `SUPABASE_URL` y `SUPABASE_STORAGE_BUCKET`.

## 4. Pendientes de cierre coordinado con Codex
- Verificar en Supabase el estado final de `7f49f424-9179-49cd-b5be-7ef8987159e3` (revocado) y ausencia de sesión posterior.
- Ejecutar limpieza controlada en Supabase producción de `REP-2026-000008`, `ORD-000004` y `ciudadano.prod.qa@example.com` (conservando catálogos e integridad/auditoría).
- Incorporar `SGIP-supervisor-windows.patch`, `entrega/documentacion-qa` (`b599a92`) y esta entrega en la integración final aprobada hacia `develop` / `main`.
