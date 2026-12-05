# Protocolo de Aceptación en Producción (`13.3.2`) · SGIP `v1.0.0`

Este protocolo define las pruebas de aceptación para la web, la API y la APK firmada contra Render y Supabase de producción.

## 1. Casos de prueba obligatorios (`PA-01` a `PA-05`)

| ID | Objetivo | Precondiciones | Pasos resumidos | Resultado esperado | Evidencia requerida |
| --- | --- | --- | --- | --- | --- |
| **PA-01** | Salud, TLS `verify-full` y migraciones | Render y Supabase producción activos; `001`–`013` aplicadas con `scripts/migrar_bd.py --production`. | Ejecutar `GET https://<url-render>/api/v1/salud` y consultar en solo lectura el historial `esquema_migraciones`. `--dry-run` enumera las migraciones del árbol local. | HTTP `200 {"ok": true}`; cero datos sensibles expuestos; `esquema_migraciones` con `001`–`013` sin duplicados. | Respuesta HTTP, cabecera `Cache-Control: no-store` y la consulta del historial aplicado. |
| **PA-02** | BFF Web HTTPS y separación de canales (`D15`, `RR-09`, `RR-10`) | Cuentas ficticias `funcionario` y `cuadrilla` en producción. | 1) Login web de `funcionario`. 2) Login web de `cuadrilla`. 3) Petición `POST` directa sin `Origin` permitido ni firma BFF. | 1) `201` con cookie `__Host-sgip_session` (`Secure; HttpOnly; SameSite=Lax`). 2) `403`. 3) `403`. | Captura de red del navegador (Microsoft Edge) y códigos HTTP. |
| **PA-03** | Android APK `release` por Wi-Fi independiente (`D15`, `RNF-03`, `RNF-011`) | APK `release` compilado con `EXPO_PUBLIC_API_URL=https://<url-render>`, firmado con `sgip-release.jks`, instalado en Moto Edge 60 Fusion usando **Wi-Fi** (sin USB, `adb reverse`, Metro, Expo Go ni servidores locales). | 1) Login `ciudadano` y `cuadrilla`. 2) Intento de login `funcionario` en APK. 3) Subida de reporte y evidencia de campo (`Idempotency-Key`). 4) Revocación del dispositivo desde Web Admin y reintento en móvil. | 1) `201` con atestación TEE + PoP ECDSA. 2) `403`. 3) `201` sin duplicados ante reintento. 4) `204` al revocar y rechazo posterior en móvil. La sesión revocada devolvió `401` en la comprobación física. | Capturas en Moto Edge 60 Fusion + consulta sin secretos en `dispositivos_moviles_atestados`. |
| **PA-04** | Flujo funcional completo e IA Gemini (`RF-001`–`RF-059`, `RR-01`–`RR-08`) | `GEMINI_API_KEY` dedicada activa en Render y bucket privado `sgip-evidencias` en Supabase. | Ejecutar los 11 pasos del [guion de demostración](guion-demostracion.md) con cuentas y reportes ficticios, incluyendo clasificación Gemini + confirmación humana, duplicados, orden, cierre, valoración e indicadores. | Transiciones de estado íntegras, archivos privados accesibles solo vía API autenticada y recomendación IA en `PENDIENTE` hasta decisión humana. | Evidencias en `ejecuciones_ia`, `recomendaciones_ia`, `reporte_historial` y capturas Web/Android. |
| **PA-05** | Cron `sgip_cron`, rendimiento `RNF-09` y monitoreo `RNF-08` | Rol `sgip_cron` con privilegios mínimos creado en Supabase. | 1) Ejecutar `python -m app.jobs.evaluar_vencimientos` contra Supabase prod (`verify-full`). 2) Medir latencias (`N >= 10`) de operaciones simples, complejas, fotos e IA (incluyendo arranque en frío). 3) Verificar monitor externo gratuito. | 1) Salida `0` sin duplicar notificaciones. 2) Tiempos calientes contrastados con `<= 2 s` / `<= 10 s` y arranque en frío documentado. 3) Monitor activo reportando estado. | Log CLI de `evaluar_vencimientos`, tabla de tiempos y captura del monitor; limpieza posterior de datos ficticios. |

## 2. Criterios globales de aprobación (`13.3.2`)
- `PA-01` a `PA-05` ejecutados sobre la infraestructura real desplegada con **datos 100 % ficticios** y **limpieza posterior** de los registros de prueba.
- `D15`, `RF-002`, `RNF-03`, `RR-09` y `RR-10` pasan a **aprobado** solo si `PA-02` y `PA-03` aprueban en producción.
- `RNF-08` (SLA `99 %`) se mantiene **pendiente/limitado por plan gratuito** salvo medición continua prolongada que lo sustente; nunca se aprueba por una prueba breve.

## 3. Plantilla de registro de resultados y evidencias

```markdown
### Registro de Ejecución 13.3.2
- **Fecha y hora (UTC-5):** YYYY-MM-DD HH:MM
- **URL pública Web/BFF:** https://...
- **URL pública API:** https://.../api/v1
- **APK release evaluado (SHA-256 firma y versión):** ...
- **Ejecutores:** ...

| Caso | Estado (`APROBADO`, `PARCIAL`, `FALLIDO`, `PENDIENTE`) | Observaciones / Tiempos medidos | Evidencia adjunta |
| --- | --- | --- | --- |
| PA-01 | | | |
| PA-02 | | | |
| PA-03 | | | |
| PA-04 | | | |
| PA-05 | | | |

- **Limpieza de datos ficticios en producción verificada:** [ ] Sí / [ ] No
- **Hallazgos o bloqueos abiertos:** ...
```

## 4. Resultado de la versión evaluada

| Caso | Estado observado | Evidencia de producción sobre `4baebb6` |
| --- | --- | --- |
| PA-01 | Aprobado | HTTPS, migraciones 001–013 y PostgreSQL con CA oficial y `verify-full`. |
| PA-02 | Aprobado | BFF en Edge, acceso de funcionario y denegaciones de canal y origen. |
| PA-03 | Aprobado según acta física y consulta de seguridad | Moto Edge 60 Fusion mediante Wi-Fi. Atestación TEE, pruebas de roles, revocación administrativa y rechazo en la APK. |
| PA-04 | Aprobado según acta física | Recorrido desde reporte Android con GPS y foto hasta orden, operación de cuadrilla, cierre, valoración y decisión de reapertura. |
| PA-05 | Parcial | Evaluador manual idempotente, latencias en caliente y arranque en frío. Faltan monitor externo, evidencia sostenida de disponibilidad y ejecución programada. |

La limpieza de los datos ficticios de esta aceptación requiere aprobación del alcance y conservación de la trazabilidad. Véase el [acta resumida](../.trace/ACEPTACION-PRODUCCION-13.3.2.md).
