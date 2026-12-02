# Infraestructura, seguridad D15 y despliegue en producción · SGIP

Preparación técnica de la **Instrucción 13.1** sobre `develop` (`8891bc6750b5420bf644d02c8f02a82e20f4faa9`). Consolida la evaluación de plataformas gratuitas permanentes, arquitectura mismo-origen en Render para evitar el tope de 4.5 MB de Vercel, PostgreSQL con `sslmode=verify-full`, migrador concurrente `001`–`012`, evaluador cada 300 s, evaluación de Android Keystore Key Attestation y rotación de credenciales.

## 1. Evaluación de plataformas gratuitas permanentes y restricciones

| Componente | Plataforma | Plan gratuito permanente y límites reales | Restricciones e impacto | Alternativa gratuita |
| --- | --- | --- | --- | --- |
| **Web + BFF + API Central** | Render (`render.yaml`) | **Free Web Service permanente** (`750 h/mes` por workspace, suspensión tras `15 min` sin tráfico, arranque en frío `30–60 s`); cron nativo es de pago. | Un solo servicio 24/7 consume ~`744 h/mes`. Render termina TLS en el borde y reenvía HTTP con `X-Forwarded-Proto: https`. | Koyeb Free Web Service / Fly.io (dentro de cuota gratuita). |
| **Alternativa descartada para uploads > 4.5 MB** | Vercel Hobby (`web/api/bff.mjs`) | Hobby gratuito (`1M` invocaciones/mes), pero **Serverless Functions limitadas a 4.5 MB** (`413 FUNCTION_PAYLOAD_TOO_LARGE`) y restricción a uso no comercial / repositorios compartidos sin equipo Pro. | **Incompatible con evidencias de 5 MiB (`RF-047`) y hasta 50 MB (`RF-015` / `D07`)** si proxea archivos. Se conserva `web/api/bff.mjs` solo como referencia, y se adopta `web/server.mjs` en Render mismo origen. | Cloudflare Pages + Workers (si no excede límites de cuerpo). |
| **PostgreSQL + Storage** | Supabase | Plan gratuito permanente (`500 MB` BD, `1 GB` Storage, `5 GB` egress/mes + `5 GB` cacheado, máx. `2` proyectos activos), **pausa tras 7 días sin actividad**. | La ejecución periódica cada 5 min evita la pausa. Para `pg_advisory_lock` y `FOR UPDATE` usar **Session mode (`5432`)** o conexión directa, no Transaction mode (`6543`). | Neon PostgreSQL (`512 MB`) + Cloudflare R2 (`10 GB`). |
| **IA Clasificación** | Gemini API (`gemini-3.5-flash-lite`) | Nivel gratuito permanente sujeto a cuotas RPM/TPM por proyecto. | Sugerencias quedan `PENDIENTE` hasta revisión humana (`RR-01`). | Degradación segura a clasificación manual (`503`). |
| **Móvil (Compilaciones)** | Expo / EAS | Plan gratuito permanente (`30` compilaciones/mes: `15` Android + `15` iOS máx., cola baja prioridad). | Suficiente para entregas académicas; compilación local `npx expo run:android` no consume cuota. | Compilación local Gradle/Android Studio (`$0`). |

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

## 5. D15 móvil sin contratar servicios (`Key Attestation` vs `Play Integrity` vs `App Attest`)

- **Android Keystore hardware-backed Key Attestation (`developer.android.com/privacy-and-security/security-key-attestation`):**
  - **Viabilidad en Expo SDK 58 (Moto Edge 60 Fusion, Android 17):** viable únicamente mediante **compilación nativa propia** (`npx expo run:android` / `eas build`) con módulo nativo Kotlin (`KeyGenParameterSpec` con `setAttestationChallenge(nonce)` en TEE/StrongBox, clave ECDSA P-256 no exportable). Expo Go no puede emitir cadenas vinculadas al paquete ni clave de firma de SGIP.
  - **Requisitos de servidor:** desafíos únicos de un solo uso (`nonce` <= 60 s, anti-repetición), verificación de cadena X.509 contra los dos certificados raíz oficiales de Google (`https://android.googleapis.com/attestation/root`, incluyendo el raíz P-384 RKP 2026) + lista de revocación CRL (`https://android.googleapis.com/attestation/status`), validación ASN.1 OID `1.3.6.1.4.1.11129.2.1.17` mediante librería oficial (nunca criptografía propia) comprobando `packageName`, digest SHA-256 del certificado de firma de SGIP, `verifiedBootState == VERIFIED` y `deviceLocked == true`, vinculación de clave pública a la sesión y tabla de revocación de dispositivos.
  - **Comparación vs Play Integrity:** Key Attestation cuesta **$0** y permite distribución directa por **APK** (sin Play Store ni pago único de `USD 25` en Google Play Console), pero implica **mayor complejidad** (módulo nativo Kotlin + verificador X.509/ASN.1/CRL en Python). Play Integrity (`USD 25` pago único, `10,000 req/día` gratis) simplifica el backend pero exige Play Store.
- **iOS (`App Attest`):** requiere compilación nativa propia y Apple Developer Program (`USD 99/año`); Apple ofrece **exención de tarifa (Fee Waiver)** para universidades/instituciones educativas acreditadas, entidades gubernamentales y sin ánimo de lucro (requiere D-U-N-S institucional y apps 100 % gratuitas).
- **Decisión pendiente para ratificación:** hasta implementar uno de los dos mecanismos en compilación nativa propia, `movil` permanece bloqueado en `APP_ENV=production` (`403`) y `D15`, `RF-002`, `RNF-03`, `RR-09` y `RR-10` se mantienen en **parcial**.

## 6. Rotación coordinada de credenciales (pendiente de ejecución)

1. Generar `SGIP_WEB_CANAL_SECRET` (>= 32 bytes aleatorios) y cargarlo en Render (`ALLOWED_WEB_ORIGIN` + `CORS_ORIGINS` = `https://<servicio>.onrender.com`).
2. Rotar `GEMINI_API_KEY` dedicada en Google AI Studio y cargarla en Render.
3. En Supabase producción: obtener `DATABASE_URL` (Session mode `:5432` con `?sslmode=verify-full`) + certificado CA oficial (`PGSSLROOTCERT`), nueva `SUPABASE_SECRET_KEY` y bucket privado `sgip-evidencias`.
4. Configurar secreto `PROD_DATABASE_URL` (rol `sgip_cron`) y variable `SGIP_PROD_CRON_ENABLED=true` en GitHub Actions tras aplicar migraciones `001`–`012`.
5. Revocar claves QA/dev previas solo tras coordinar con el equipo.
