# Guion de Demostración y Sustentación Técnica · SGIP `v1.0.0`

## 1. Datos ficticios sugeridos para la demostración
- **Ciudadano:** `Laura Gómez (Ficticia)` · `ciudadano.demo@example.com` (Web / Android APK).
- **Funcionario:** `Carlos Mejía (Ficticio)` · `funcionario.demo@example.com` (Solo Web).
- **Cuadrilla:** `Cuadrilla Alumbrado Norte` (`cuadrilla.demo@example.com`, Solo Android APK).
- **Administrador:** `Admin Demo` · `admin.demo@example.com` (Solo Web).

## 2. Escenario de demostración extremo a extremo (11 pasos)
1. **Registro e inicio de sesión ciudadano (Android APK):** registrar a `ciudadano.demo@pereira.test` (`201`, sin sesión automática) e iniciar sesión verificando atestación Android Keystore + PoP.
2. **Creación de reporte en Android:** reportar luminaria apagada en `Calle 19 # 8-34, Pereira` con coordenadas aproximadas y fotografía de prueba (`JPG`/`WEBP`).
3. **Visualización en Web (Funcionario):** ingresar en Web (`__Host-sgip_session` vía BFF) y abrir el reporte recién creado en la bandeja.
4. **Clasificación asistida con Gemini:** consultar la recomendación generada por `gemini-3.5-flash-lite` (estado `PENDIENTE`, datos anonimizados).
5. **Revisión humana (`RR-01`, `RR-02`):** el funcionario aprueba o ajusta la categoría y prioridad; el reporte pasa a `clasificado`.
6. **Gestión de duplicados (`RN-01`, `RR-05`):** crear un segundo reporte del mismo ciudadano, categoría y zona en `< 60 s` y mostrar el candidato detectado para revisión manual (descartar o confirmar).
7. **Creación y asignación de orden de trabajo (`RR-06`, `RR-07`):** crear la orden asociada al reporte y asignarla a `Cuadrilla Alumbrado Norte` verificando compatibilidad de área y capacidades.
8. **Atención en campo desde Android (`RR-10`):** iniciar sesión como `cuadrilla.demo@pereira.test` en el APK, aceptar la orden, iniciar actividad, pausar con motivo, reanudar y finalizar.
9. **Evidencias de campo e idempotencia:** adjuntar fotos `antes`, `durante` y `despues` verificando `Idempotency-Key` ante reintentos.
10. **Cierre, notificación y validación ciudadana:** desde Web, el funcionario confirma resolución y cierra el caso; en Android, el ciudadano lee la notificación en su buzón y registra su valoración (`satisfactoria`).
11. **Indicadores y trazabilidad administrativa:** desde Web, mostrar el panel de indicadores (`RF-054`–`RF-059`), historial completo del reporte/orden y demostración de rechazo de rol por canal (`funcionario` rechazado `403` en Android; `cuadrilla` rechazada `403` en Web).

## 3. Guion breve de sustentación técnica
- **Arquitectura:** Monolito modular en capas (`FastAPI`), BFF mismo-origen (`Node`), cliente Android (`Expo SDK 58` APK firmado), PostgreSQL + Storage privado (`Supabase`) y Gemini API (`gemini-3.5-flash-lite`).
- **Seguridad (`D15`):** separación estricta de canales sin confiar en cabeceras declaradas; HMAC-SHA256 + `__Host-` en Web; Android Keystore `TEE/StrongBox` + verificación X.509/CRL Google + PoP ECDSA P-256 + anti-replay + revocación de dispositivos.
- **Integridad:** transacciones atómicas `FOR UPDATE`, sesión única (`RR-08`), migrador `001`–`013` con `pg_advisory_lock` e idempotencia de evidencias (`012`).

## 4. Pruebas a repetir obligatoriamente tras el despliegue en producción (`13.2.2`)
1. `GET /api/v1/salud` sobre la URL HTTPS pública de Render.
2. Flujo completo BFF Web (`__Host-sgip_session` `Secure`, rechazo `403` sin `Origin` permitido, subida de evidencia `> 5 MB`).
3. Instalación del APK `release` compilado con la URL HTTPS desplegada en Moto Edge 60 Fusion usando **Wi-Fi** (sin USB, `adb reverse`, Metro, Expo Go ni servidores locales) y verificación de los 4 roles + revocación.
4. Ejecución de `python -m app.jobs.evaluar_vencimientos` con rol `sgip_cron` y `sslmode=verify-full` contra Supabase producción.
5. Medición de latencias reales (`RNF-09` incluyendo arranque en frío) y captura en `docs/evidencias-y-limitaciones.md`.

## 5. Procedimiento de recuperación ante fallos y alternativa local (sin desactivar seguridad)

### Recuperación en demostración en vivo
- **Render suspendido (`502`/latencia inicial):** consultar `GET /api/v1/salud` con antelación para despertar la instancia.
- **Límite o indisponibilidad de Gemini (`429`/`503`):** continuar la demostración usando clasificación manual (`PATCH /api/v1/reportes/{id}/clasificacion`, `RR-01`/`RR-02`).
- **Fallo de red móvil durante subida de evidencia:** conservar la pantalla abierta y reintentar; el cliente conserva `Idempotency-Key` (`012`).

### Alternativa local verificada (manteniendo `APP_ENV=production` y `D15`)
Verificada en Windows (`sgip_demo_local`, `001`–`013`):
1. **Base de datos y API (`uvicorn`):** PostgreSQL 16.16 local con `001`–`013` y `uvicorn app.main:app --host 127.0.0.1 --port 18010 --proxy-headers --forwarded-allow-ips=127.0.0.1` en `APP_ENV=production` (`HTTPSRedirectMiddleware` activo: sin `X-Forwarded-Proto: https` devuelve `307`).
2. **Proxy TLS + BFF Web (`web/server.mjs`):** el BFF Node exige `Origin` permitido y firma HMAC (`403` si falta); en navegador se requiere terminación TLS local (p. ej. proxy inverso HTTPS con certificado local confiable) para que las cookies `__Host-sgip_session` (`Secure`) sean enviadas por el navegador. Con `X-Forwarded-Proto: https` en loopback confiable, `funcionario` obtiene `201` con `__Host-sgip_session` (`Secure`) y `cuadrilla` es rechazada (`403`).
3. **APK Android (`URL` embebida):** la APK `release` (`assembleRelease`) embebe `EXPO_PUBLIC_API_URL` al compilar; por ello, una APK compilada para Render **no** puede apuntar a `127.0.0.1`. Para respaldo local USB sin internet debe mantenerse instalada la compilación USB de respaldo (`assembleDebug` firmada con `sgip-release.jks`) conectada vía `adb reverse` (`18010`/`8081`); sin atestación válida, el backend responde `403`.
4. **Gemini sin internet:** si no hay conectividad externa, Gemini devuelve error controlado (`503`) y el funcionario clasifica manualmente.
