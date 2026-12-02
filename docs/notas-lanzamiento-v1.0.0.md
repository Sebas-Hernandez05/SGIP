# Borrador de Notas de Lanzamiento `v1.0.0` y Lista de Verificación · SGIP

> **Estado:** borrador preparado en la instrucción `13.3.1` (`entrega/documentacion-qa`). Las URLs definitivas y métricas de producción se completarán al concluir `13.2.2`.

## 1. Notas de lanzamiento `SGIP v1.0.0` (Alcance: Web + Android APK)
- **Plataformas oficiales:** Aplicación Web (`React + Vite + BFF Node mismo-origen`) y Aplicación Móvil Android (`Expo SDK 58`, APK propio firmado `com.sgip.pereira.movil`). *iOS excluido del alcance `v1.0.0`.*
- **Funcionalidades incluidas (`RF-001`–`RF-059`):**
  - Registro e inicio de sesión con sesión única por dispositivo (`RR-08`).
  - Gestión de cuentas, parametrización, acuerdos de atención y cuadrillas compatibles (`RR-07`).
  - Reportes ciudadanos con geolocalización y evidencias en bucket privado (`Supabase Storage`).
  - Detección de candidatos duplicados (`RN-01`, revisión humana `RR-05`) y clasificación asistida con Gemini (`gemini-3.5-flash-lite`, revisión humana `RR-01`/`RR-02`).
  - Órdenes de trabajo, operación de cuadrillas en campo (`aceptar`, `iniciar`, `pausar`, `reanudar`, `finalizar`), evidencias `antes`/`despues` idempotentes (`Idempotency-Key`, migración `012`).
  - Comunicaciones internas, solicitudes de información, cierre, valoración ciudadana, reapertura, indicadores y evaluador periódico de vencimientos (`300 s`).
- **Seguridad (`D15`):** BFF Web firmado con HMAC-SHA256 + cookie `__Host-sgip_session` y autenticación nativa Android con Keystore hardware-backed Key Attestation + PoP ECDSA P-256 + revocación (`013`).

## 2. Lista de verificación para la entrega final (`13.3`)
- [x] Migraciones `001`–`013` verificadas con aplicación idempotente y reversión probada.
- [x] Documentación técnica, manuales de usuario, arquitectura/diagramas, diccionario de datos, API, integración Gemini, seguridad D15 y guion de demostración completados.
- [x] Auditoría de vulnerabilidades sin hallazgos críticos ni altos (`0` Python OSV, `0` web npm, `0` críticas/altas móvil).
- [ ] Despliegue de producción en Render + Supabase (`13.2.2`) con URLs HTTPS públicas verificadas.
- [ ] APK `release` definitivo compilado contra la URL HTTPS desplegada y probado por datos móviles.
- [ ] Medición de latencias `RNF-09` en producción y monitoreo gratuito de disponibilidad (`RNF-08` documentado con límites de plan gratuito).
- [ ] Integración aprobada de `entrega/despliegue` y `entrega/documentacion-qa` en `develop` y publicación `v1.0.0` en `main`.
