# Infraestructura, seguridad D15 y despliegue en producción · SGIP

Preparación técnica de la **Instrucción 13.1** sobre `develop` (`8891bc6750b5420bf644d02c8f02a82e20f4faa9`). Consolida la evaluación de plataformas gratuitas permanentes, arquitectura mismo-origen en Render para evitar el tope de 4.5 MB de Vercel, PostgreSQL con `sslmode=verify-full`, migrador concurrente `001`–`012`, evaluador cada 300 s, evaluación de Android Keystore Key Attestation y rotación de credenciales.

## 1. Evaluación de plataformas gratuitas permanentes y restricciones

| Componente | Plataforma | Plan gratuito permanente y límites reales | Restricciones e impacto | Alternativa gratuita |
| --- | --- | --- | --- | --- |
| **Web + BFF + API Central** | Render (`render.yaml`) | **Free Web Service permanente** (`750 h/mes` por workspace, suspensión tras `15 min` sin tráfico, arranque en frío `30–60 s`); cron nativo es de pago. | Un solo servicio 24/7 consume ~`744 h/mes`. Render termina TLS en el borde y reenvía HTTP con `X-Forwarded-Proto: https`. | Koyeb Free Web Service / Fly.io (dentro de cuota gratuita). |
| **Alternativa descartada para uploads > 4.5 MB** | Vercel Hobby (`web/api/bff.mjs`) | Hobby gratuito (`1M` invocaciones/mes), pero **Serverless Functions limitadas a 4.5 MB** (`413 FUNCTION_PAYLOAD_TOO_LARGE`) y restricción a uso no comercial / repositorios compartidos sin equipo Pro. | **Incompatible con evidencias de 5 MiB (`RF-047`) y hasta 50 MB (`RF-015` / `D07`)** si proxea archivos. Se conserva `web/api/bff.mjs` solo como referencia, y se adopta `web/server.mjs` en Render mismo origen. | Cloudflare Pages + Workers (si no excede límites de cuerpo). |
| **PostgreSQL + Storage** | Supabase | Plan gratuito permanente (`500 MB` BD, `1 GB` Storage, `5 GB` egress/mes + `5 GB` cacheado, máx. `2` proyectos activos), **pausa tras 7 días sin actividad**. | La ejecución periódica cada 5 min evita la pausa. Para `pg_advisory_lock` y `FOR UPDATE` usar **Session mode (`5432`)** o conexión directa, no Transaction mode (`6543`). | Neon PostgreSQL (`512 MB`) + Cloudflare R2 (`10 GB`). |
| **IA Clasificación** | Gemini API (`gemini-3.5-flash-lite`) | Nivel gratuito permanente sujeto a cuotas RPM/TPM por proyecto. | Sugerencias quedan `PENDIENTE` hasta revisión humana (`RR-01`). | Degradación segura a clasificación manual (`503`). |
| **Móvil (Compilaciones Android)** | Expo / Gradle local (`assembleRelease`) | Compilación local con JDK 17 + Android SDK (`$0`, sin consumir cuota EAS); EAS gratuito (`30` compilaciones Android/mes) opcional. | **Alcance oficial:** únicamente **Web** y **Android (APK propio firmado)**. **iOS queda excluido** de la versión `v1.0.0`. | Compilación local Gradle (`$0`). |

## 2. Arquitectura mismo-origen Web + BFF en Render (hasta 50 MB)

- `web/server.mjs` sirve `web/dist` y proxea `/api/v1/*` hacia `uvicorn` (`127.0.0.1:8000`) dentro del mismo contenedor Render (`render.yaml`):
  - **Sin límite de 4.5 MB:** admite subidas multiparte de `5 MiB` y hasta `50 MB` y descargas binarias autenticadas sin exponer credenciales de Supabase Storage.
  - **Cookie `__Host-sgip_session`:** `HttpOnly; Secure; SameSite=Lax; Path=/` en el mismo origen HTTPS.
  - **Protección HMAC y anti-reutilización:** elimina `X-SGIP-Canal-Firma`, `X-SGIP-Canal-Ts` y `X-SGIP-QA-Canal` externos, valida `Origin` / `Sec-Fetch-Site` contra `ALLOWED_WEB_ORIGIN` (protección CSRF) y firma `HMAC-SHA256(SGIP_WEB_CANAL_SECRET, "web:{ts}:{origin}:{method}:{path_y_query}")` dentro de ±60 s sobre loopback (`< 1 ms`), evitando desfases por arranque en frío de Render.

## 3. PostgreSQL remoto con TLS `verify-full` y `scripts/migrar_bd.py`

- **TLS (`backend/app/core/database.py`):** en `APP_ENV=production` para todo host remoto, exige `sslmode` en `{require, verify-ca, verify-full}` (por defecto `verify-full` cuando se configura `PGSSLROOTCERT` con el certificado CA oficial de Supabase, y `require` en caso contrario); rechaza `disable`/`allow`/`prefer`. Las excepciones locales aplican únicamente a hosts loopback (`127.0.0.1`, `localhost`, `::1`) para pruebas controladas.
- **Migrador reproducible (`scripts/migrar_bd.py`):**
  - Bloqueo exclusivo concurrente mediante `pg_advisory_lock(74839201)` (liberado en `finally`).
  - Ejecución ordenada `001`–`012` con `ROLLBACK` automático ante fallo de SQL sin registrar la versión fallida en `esquema_migraciones`, conservando los datos existentes.

## 4. Periodicidad de vencimientos (`300 s = 5 min`)

- **Workflow `.github/workflows/evaluar-vencimientos.yml`:** mantiene estrictamente la periodicidad ratificada de **5 minutos** (`*/5 * * * *`) en la rama predeterminada (`develop`), ejecutando `python -m app.jobs.evaluar_vencimientos` sin exponer endpoints HTTP anónimos y funcionando aunque Render suspenda el Web Service.
- **Cuotas y retrasos:** al ser `Sebas-Hernandez05/SGIP` un repositorio **público**, los runners estándar de GitHub Actions son **gratuitos e ilimitados**. **Limitación documentada:** el programador `schedule` de GitHub Actions puede presentar retrasos de `5–30+ min` en horas pico UTC; si en el futuro se requiere puntualidad estricta al segundo sin costo, habría que evaluar un trabajador externo o un endpoint firmado HMAC con `cron-job.org` (pendiente de ratificación si se desea).
- **Privilegios mínimos recomendados:** crear un rol `sgip_cron` en PostgreSQL para `PROD_DATABASE_URL` con únicamente `SELECT` en `ordenes_trabajo`, `reportes`, `ciudadanos`, `estados_sistema` y `SELECT, INSERT` en `notificaciones` y `notificacion_destinatarios`, conservando `FOR UPDATE` e idempotencia.

## 5. D15 móvil sin contratar servicios (`Android Keystore Key Attestation`)

- **Alcance de plataformas (ratificado 02/12/2026):** las únicas plataformas oficiales de SGIP son **Aplicación web** y **Aplicación móvil Android mediante APK propio firmado**. **iOS queda excluido del alcance de la versión `v1.0.0`** (no se desarrolla `App Attest` ni se contrata Apple Developer Program).
- **Android Keystore hardware-backed Key Attestation (implementado y verificado en 13.2.1):**
  - **Módulo nativo y APK firmado:** `mobile/modules/sgip-key-attestation` (`com.sgip.pereira.movil`) compilado y firmado con keystore privado fuera de Git (`SHA-256: 540a6faca4e04ee2f1dd88a2be3def9d1d8dd918cb296d9efea594f9e1fd1ac8`), generando `sgip-pereira-v1.0.0-release.apk` (`$0`, distribución directa por APK).
  - **Compilación de prueba USB vs APK `release` independiente:**
    - *Prueba física USB (`assembleDebug` firmada con `sgip-release.jks`):* requiere Metro (`8081`) y túnel `adb reverse` (`18000`) porque `__DEV__=true` habilita `http://127.0.0.1` en loopback local.
    - *APK `release` definitivo (`assembleRelease` firmado con `sgip-release.jks`):* embebe `assets/index.android.bundle` (bytecode Hermes) y `libhermesvm.so`, por lo que se ejecuta **sin Metro ni Expo Go** y exige `EXPO_PUBLIC_API_URL=https://...` al compilar para el despliegue `13.2.2`.
  - **Respaldo seguro del keystore:** `sgip-release.jks` y `sgip-release-pass.txt` permanecen fuera de Git (`SGIP-entorno/privado/`), con copia de respaldo cifrada/offline bajo custodia del responsable para futuras actualizaciones de firma del APK.
  - **Verificación en servidor (`backend/app/core/android_attestation.py`, migración `013`):** desafíos únicos (`<= 60 s`), cadena X.509 contra raíces Google + CRL (`android.googleapis.com/attestation/status`), OID `1.3.6.1.4.1.11129.2.1.17` (`packageName`, digest de firma, `VERIFIED`, `deviceLocked=true`, TEE/StrongBox), PoP ECDSA P-256 + anti-repetición y revocación de dispositivos.
  - **Aceptación física (`APP_ENV=production`):** verificada en **Moto Edge 60 Fusion** (Android 17, `TEE` nivel 1) para `ciudadano`, `cuadrilla`, rechazo de `funcionario` (`403`), rechazo de `X-SGIP-QA-Canal`/no atestados (`403`) y revocación administrativa (`204`).
- **Estado:** `D15`, `RF-002`, `RNF-03`, `RR-09` y `RR-10` tienen el canal Android nativo verificado en `APP_ENV=production` y permanecen en **parcial** únicamente hasta desplegar y verificar el BFF web en producción (`13.2.2`).

## 6. Plan restante y rotación coordinada de credenciales (pendiente de ejecución)

**Etapas restantes del proyecto (sin contratación de servicios de pago):**
- **13.2.2:** despliegue definitivo de Web (BFF mismo-origen en Render) y Android (APK `release` compilado contra la URL HTTPS desplegada).
- **13.3:** documentación y entrega final.
- **Publicación estable `v1.0.0` en `main`.**

1. Generar `SGIP_WEB_CANAL_SECRET` (>= 32 bytes aleatorios) y cargarlo en Render (`ALLOWED_WEB_ORIGIN` + `CORS_ORIGINS` = `https://<servicio>.onrender.com`), junto con `SGIP_ANDROID_PACKAGE=com.sgip.pereira.movil` y `SGIP_ANDROID_SIGNER_SHA256=540a6faca4e04ee2f1dd88a2be3def9d1d8dd918cb296d9efea594f9e1fd1ac8`.
2. Rotar `GEMINI_API_KEY` dedicada en Google AI Studio y cargarla en Render.
3. En Supabase producción: obtener `DATABASE_URL` (Session mode `:5432` con `?sslmode=verify-full`) + certificado CA oficial (`PGSSLROOTCERT`), nueva `SUPABASE_SECRET_KEY` y bucket privado `sgip-evidencias`.
4. Configurar secreto `PROD_DATABASE_URL` (rol `sgip_cron`) y variable `SGIP_PROD_CRON_ENABLED=true` en GitHub Actions tras aplicar migraciones `001`–`013`.
5. Revocar claves QA/dev previas solo tras coordinar con el equipo.
