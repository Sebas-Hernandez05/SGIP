# D15 · Seguridad del canal operativo en producción

Cubre **D15**, **RF-002**, **RNF-03**, **RR-09** (`funcionario` solo web) y **RR-10** (`cuadrilla` solo móvil).

## 1. Solución implementada para Web (BFF / proxy confiable)

En `APP_ENV=production`, `backend/app/controllers/sessions.py` (`_production_channel_verified`) no confía únicamente en `X-SGIP-Canal: web` ni en identificadores declarados por el cliente:
- En `APP_ENV=production`, `backend/app/controllers/sessions.py` (`_production_channel_verified`) exige coincidencia de `Origin` contra `CORS_ORIGINS` (`https://...`), cookie `__Host-sgip_session` (`HttpOnly; Secure; SameSite=Lax`) y cabeceras `X-SGIP-Canal-Ts` + `X-SGIP-Canal-Firma` firmadas con `HMAC-SHA256(SGIP_WEB_CANAL_SECRET, "web:{ts}:{origin}:{method}:{path_y_query}")` dentro de una ventana de ±60 s.
- El proxy BFF mismo-origen en `web/server.mjs` + `web/api/bff.mjs` elimina cualquier cabecera `X-SGIP-Canal-Firma`, `X-SGIP-Canal-Ts` o `X-SGIP-QA-Canal` enviada por el usuario externo, valida `Origin`/`Sec-Fetch-Site`, admite cargas multiparte de hasta `50 MB` sin el tope de `4.5 MB` de Vercel e inyecta la firma HMAC antes de reenviar a FastAPI.
- En `APP_ENV=qa`, se conserva `_qa_verified` (`X-SGIP-QA-Canal`) exclusivamente para pruebas automatizadas y locales.

## 2. Evaluación técnica para Móvil (Expo SDK 58: Expo Go vs compilación nativa)

- **Expo Go:** se ejecuta bajo el paquete y firma oficial de Expo (`host.exp.exponent`), por lo que **no** puede emitir tokens de **Google Play Integrity API** ni **Apple App Attest** vinculados a nuestro identificador de aplicación. Por seguridad, en `APP_ENV=production` el backend rechaza (`403`) el canal `movil` mientras no exista atestación nativa verificada.
- **Compilación nativa propia (`eas build` / `npx expo run:android|ios`):**
  - **Android (Play Integrity API vs Android Keystore Key Attestation):**
    - *Play Integrity API:* compilación nativa propia, Google Play Console (USD 25 pago único) y Google Cloud (`10 000` req/día gratis).
    - *Android Keystore hardware-backed Key Attestation:* **$0** y compatible con distribución directa por **APK** en compilación nativa propia (Moto Edge 60 Fusion, Android 17 TEE/StrongBox + RKP), usando desafío `nonce` de servidor, validación X.509 contra raíces Google + CRL (`android.googleapis.com/attestation/status`), OID `1.3.6.1.4.1.11129.2.1.17` (`packageName`, firma APK, `VERIFIED`/`deviceLocked`), vinculación a sesión y revocación de dispositivos. Mayor complejidad nativa/backend.
  - **iOS (App Attest / DeviceCheck):** requiere compilación nativa propia y cuenta activa de **Apple Developer Program** (USD 99/año, con opción de exención *Fee Waiver* para instituciones educativas acreditadas, ONG o gobierno).
  - **Estado:** `D15`, `RR-09` y `RR-10` permanecen en **parcial** hasta desplegar el BFF en producción y ratificar/implementar la atestación móvil nativa.
- **Estado:** `D15`, `RR-09` y `RR-10` permanecen en estado **parcial** hasta desplegar el proxy BFF web en producción y habilitar la compilación nativa móvil con atestación.
