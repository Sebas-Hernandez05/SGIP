# D15 · Seguridad del canal operativo en producción

Cubre **D15**, **RF-002**, **RNF-03**, **RR-09** (`funcionario` solo web) y **RR-10** (`cuadrilla` solo móvil).

## 1. Solución implementada para Web (BFF / proxy confiable)

En `APP_ENV=production`, `backend/app/controllers/sessions.py` (`_production_channel_verified`) no confía únicamente en `X-SGIP-Canal: web` ni en identificadores declarados por el cliente:
- En `APP_ENV=production`, `backend/app/controllers/sessions.py` (`_production_channel_verified`) exige coincidencia de `Origin` contra `CORS_ORIGINS` (`https://...`), cookie `__Host-sgip_session` (`HttpOnly; Secure; SameSite=Lax`) y cabeceras `X-SGIP-Canal-Ts` + `X-SGIP-Canal-Firma` firmadas con `HMAC-SHA256(SGIP_WEB_CANAL_SECRET, "web:{ts}:{origin}:{method}:{path_y_query}")` dentro de una ventana de ±60 s.
- El proxy BFF mismo-origen en `web/server.mjs` + `web/api/bff.mjs` elimina cualquier cabecera `X-SGIP-Canal-Firma`, `X-SGIP-Canal-Ts` o `X-SGIP-QA-Canal` enviada por el usuario externo, valida `Origin`/`Sec-Fetch-Site`, admite cargas multiparte de hasta `50 MB` sin el tope de `4.5 MB` de Vercel e inyecta la firma HMAC antes de reenviar a FastAPI.
- En `APP_ENV=qa`, se conserva `_qa_verified` (`X-SGIP-QA-Canal`) exclusivamente para pruebas automatizadas y locales.

## 2. Evaluación técnica para Móvil (Expo SDK 58: Expo Go vs compilación nativa)

- **Expo Go:** se ejecuta bajo el paquete y firma oficial de Expo (`host.exp.exponent`), por lo que **no** puede emitir tokens de **Google Play Integrity API** ni **Apple App Attest** vinculados a nuestro identificador de aplicación. Por seguridad, en `APP_ENV=production` el backend rechaza (`403`) el canal `movil` mientras no exista atestación nativa verificada.
- **Compilación nativa propia (`npx expo run:android` / Gradle local):**
  - **Android (Android Keystore hardware-backed Key Attestation — implementado y verificado en 13.2.1):**
    - Paquete estable `com.sgip.pereira.movil` (con módulo nativo `mobile/modules/sgip-key-attestation`), keystore de lanzamiento protegido fuera de Git (`540a6faca4e04ee2f1dd88a2be3def9d1d8dd918cb296d9efea594f9e1fd1ac8`) y APK firmado `sgip-pereira-v1.0.0-release.apk`.
    - Flujo completo en `APP_ENV=production` (`backend/app/core/android_attestation.py`, migración `013_atestacion_movil`): desafío único (`POST /api/v1/sesiones/movil/desafio`), registro de dispositivo (`POST /api/v1/sesiones/movil/registrar-dispositivo`) con validación X.509 contra raíces Google + CRL (`android.googleapis.com/attestation/status`), OID `1.3.6.1.4.1.11129.2.1.17` (`packageName`, digest de firma, `VERIFIED`, `deviceLocked=true`, TEE/StrongBox), prueba de posesión ECDSA P-256 + anti-repetición por nonce y revocación (`POST /api/v1/sesiones/movil/dispositivos/{id}/revocar`).
    - Verificado físicamente en **Moto Edge 60 Fusion** (Android 17, `TEE` nivel 1) con `APP_ENV=production`: `ciudadano` y `cuadrilla` admitidos con PoP, `funcionario` rechazado (`403`), `X-SGIP-QA-Canal` y clientes sin atestación rechazados (`403`), y revocación de dispositivo persistida (`204`).
  - **Alcance de plataformas (ratificado 02/12/2026):** las únicas plataformas oficiales de SGIP para la entrega `v1.0.0` son **Web** y **Android (APK propio firmado)**. **iOS queda excluido del alcance de esta versión** (no se desarrolla `App Attest`).
- **Estado:** `D15`, `RR-09` y `RR-10` tienen el canal Android nativo verificado en `APP_ENV=production` y permanecen en estado **parcial** únicamente hasta desplegar y verificar el proxy BFF web en producción (13.2.2).
