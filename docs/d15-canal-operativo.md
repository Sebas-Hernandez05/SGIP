# D15 · Seguridad del canal operativo en producción

Cubre **D15**, **RF-002**, **RNF-03**, **RR-09** (`funcionario` solo web) y **RR-10** (`cuadrilla` solo móvil).

## 1. Solución implementada para Web (BFF / proxy confiable)

En `APP_ENV=production`, `backend/app/controllers/sessions.py` (`_production_channel_verified`) no confía únicamente en `X-SGIP-Canal: web` ni en identificadores declarados por el cliente:
- Exige coincidencia de `Origin` contra `CORS_ORIGINS` (`https://...`), cookie `__Host-sgip_session` (`HttpOnly; Secure; SameSite=Lax`) y cabeceras `X-SGIP-Canal-Ts` + `X-SGIP-Canal-Firma` firmadas con `HMAC-SHA256(SGIP_WEB_CANAL_SECRET, "web:{ts}:{origin}:{method}:{path}")` dentro de una ventana de ±60 s.
- El proxy inverso o BFF oficial debe eliminar cualquier cabecera `X-SGIP-Canal-Firma` / `X-SGIP-Canal-Ts` enviada por el usuario externo e inyectar la firma antes de reenviar a FastAPI.
- En `APP_ENV=qa`, se conserva `_qa_verified` (`X-SGIP-QA-Canal`) exclusivamente para pruebas automatizadas y locales.

## 2. Evaluación técnica para Móvil (Expo SDK 58: Expo Go vs compilación nativa)

- **Expo Go:** se ejecuta bajo el paquete y firma oficial de Expo (`host.exp.exponent`), por lo que **no** puede emitir tokens de **Google Play Integrity API** ni **Apple App Attest** vinculados a nuestro identificador de aplicación. Por seguridad, en `APP_ENV=production` el backend rechaza (`403`) el canal `movil` mientras no exista atestación nativa verificada.
- **Compilación nativa propia (`eas build` / `npx expo run:android|ios`):**
  - **Android (Play Integrity API):** requiere compilación nativa propia, registro en Google Play Console y proyecto Google Cloud. Costo: gratuito hasta 10 000 solicitudes/día (nivel estándar); sin costo adicional si se mantiene dentro de la cuota.
  - **iOS (App Attest / DeviceCheck):** requiere compilación nativa propia y cuenta activa de **Apple Developer Program** (costo anual USD 99).
- **Estado:** `D15`, `RR-09` y `RR-10` permanecen en estado **parcial** hasta desplegar el proxy BFF web en producción y habilitar la compilación nativa móvil con atestación.
