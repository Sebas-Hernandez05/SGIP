# Borrador de Notas de Lanzamiento `v1.0.0` y Lista de Verificación · SGIP

> **Estado:** candidata pendiente de aprobación. Producción sirve `4baebb6` en [Web](https://sgip-web-api.onrender.com/) y [salud de la API](https://sgip-web-api.onrender.com/api/v1/salud).

## 1. Notas de lanzamiento `SGIP v1.0.0` (Alcance: Web + Android APK)
- **Plataformas oficiales:** Aplicación Web (`React + Vite + BFF Node mismo-origen`) y Aplicación Móvil Android (`Expo SDK 58`, APK propio firmado `com.sgip.pereira.movil`). *iOS excluido del alcance `v1.0.0`.*
- **Funcionalidades incluidas (`RF-001`–`RF-059`):**
  - Registro e inicio de sesión con sesión única por dispositivo (`RR-08`).
  - Gestión de cuentas, parametrización, acuerdos de atención y cuadrillas compatibles (`RR-07`).
  - Reportes ciudadanos con geolocalización y evidencias en bucket privado (`Supabase Storage`).
  - Detección de candidatos duplicados (`RN-01`, revisión humana `RR-05`) y clasificación asistida con Gemini (`gemini-3.5-flash-lite`, revisión humana `RR-01`/`RR-02`).
  - Órdenes de trabajo, operación de cuadrillas en campo (`aceptar`, `iniciar`, `pausar`, `reanudar`, `finalizar`), evidencias `antes`/`despues` idempotentes (`Idempotency-Key`, migración `012`).
  - Comunicaciones internas, solicitudes de información, cierre, valoración ciudadana, reapertura, indicadores y evaluador de vencimientos, verificado manualmente. La ejecución programada está desactivada hasta la integración autorizada.
- **Seguridad (`D15`):** BFF Web firmado con HMAC-SHA256 + cookie `__Host-sgip_session` y autenticación nativa Android con Keystore hardware-backed Key Attestation + PoP ECDSA P-256 + revocación (`013`).

## 2. Lista de verificación para la entrega final (`13.3`)
- [x] Migraciones `001`–`013` verificadas con aplicación idempotente y reversión probada.
- [x] Documentación técnica, manuales de usuario, arquitectura/diagramas, diccionario de datos, API, integración Gemini, seguridad D15 y guion de demostración completados.
- [x] Auditoría de vulnerabilidades sin hallazgos críticos ni altos (`0` Python OSV, `0` web npm, `0` críticas/altas móvil).
- [x] Despliegue de producción en Render + Supabase (`13.2.2`) con URLs HTTPS públicas verificadas.
- [x] APK `release` firmado, verificado contra la URL HTTPS desplegada y aceptado físicamente por Wi-Fi.
- [x] Mediciones iniciales de rendimiento. `RNF-09` queda **parcial** por latencias y arranque en frío.
- [ ] Monitor externo y evidencia sostenida de disponibilidad. `RNF-08` queda **pendiente**.
- [ ] Integraciones autorizadas en `develop` y `main`, publicación de `v1.0.0` y activación verificada del evaluador.

## APK para distribución

Archivo `sgip-pereira-v1.0.0-release.apk`, 101.599.433 bytes, paquete `com.sgip.pereira.movil`, versión `1.0.0`. Suma SHA-256 `41e57e6340de500e40f55ebeae34f849b5f95d8d69b0038ef3ce4db3053bc02d`. Certificado SHA-256 `540a6faca4e04ee2f1dd88a2be3def9d1d8dd918cb296d9efea594f9e1fd1ac8`.

Después de la publicación, descarga el APK y su archivo de suma desde GitHub Releases. Verifica la suma, abre el archivo en Android y autoriza temporalmente la instalación para la aplicación que lo abre. Tras instalar, puedes retirar ese permiso. El APK apunta a Render y funciona de forma autónoma.

## Publicación tras aprobación

1. Verificar las puntas remotas y la huella con `python3 scripts/entrega.py preparar`. Tras recibir la aprobación exacta, ejecutar el procedimiento de commit y push de `AGENTS.md` sobre la rama candidata y verificar su SHA remoto.
2. Abrir un PR de la rama candidata a `develop`. Confirmar backend, scripts, BFF, móvil y supervisor Windows en CI. Integrar el PR únicamente con autorización explícita.
3. Preparar el PR de `develop` a `main`. Verificar CI y obtener la aprobación de promoción. Registrar el SHA estable resultante.
4. Con Render automático desactivado, desplegar manualmente el SHA estable autorizado en el servicio existente. Verificar que el deploy sirve ese SHA, la misma URL, HTTPS, salud y contratos D15. Ejecutar la comprobación de servicios con credenciales dedicadas.
5. Comprobar en `develop` el workflow del evaluador, su secreto de rol mínimo y la CA oficial. Tras aprobar su activación, poner `SGIP_PROD_CRON_ENABLED=true`, verificar un despacho manual y registrar los primeros eventos reales `schedule`. Volver a `false` ante fallos que requieran intervención.
6. Con autorización de publicación y decisión resuelta sobre el artefacto Android, crear `v1.0.0` en el SHA estable de `main`. Crear la Release de GitHub con las notas, el APK firmado y su archivo SHA-256. La APK se adjunta como asset de Release y se mantiene fuera de Git.
7. Descargar el APK desde la Release, comparar su SHA-256 y verificar firma y paquete. Registrar Release, SHA desplegado, resultado de aceptación y limitaciones en Notion.
