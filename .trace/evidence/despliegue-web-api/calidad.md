# Revisión de calidad del despliegue web y API

Revisión local del 02/12/2026 sobre la base `9704b42b8a2ddbbba9d2b09e9e3e3f8050cfb740` y los cambios de `entrega/despliegue-web-api` pendientes de huella y aceptación. Se usaron Python 3.13.18 y PostgreSQL 16.16 nativo en clústeres vacíos exclusivos. Cada ejecución detuvo y retiró su clúster temporal. La revisión conserva el trabajo Android y D15 del otro agente.

| Verificación | Resultado | Evidencia |
| --- | --- | --- |
| Regresión backend | 102 aprobadas, cero omitidas, 24,22 segundos | `backend-qa.txt` |
| Scripts | 20 aprobadas, cero omitidas, 20,95 segundos | `scripts-qa.txt` |
| Migrador dentro de scripts | Instalación 001–012, segunda ejecución sin cambios, rollback SQL y de registro, exclusión concurrente y validación TLS | `scripts-qa.txt` |
| Supervisor dentro de scripts | Un hijo fallido retira al otro y SIGTERM detiene ambos | `scripts-qa.txt` |
| Integración real local | Web compilada, BFF, API y PostgreSQL nativo, con el supervisor de Render | `render-smoke-local.txt` |
| Web y BFF | Lint, build, cuatro pruebas BFF y validación del esquema Render aprobados | `render-local.txt` |
| Roles mínimos y RLS | API, cron, trigger y vista operativos; accesos anon/authenticated denegados; idempotencia verificada | `datos-permisos-local.txt` |
| Roles y canal local | Login administrativo HMAC, cookie segura, sesión/roles y denegaciones | `render-smoke-local.txt` |

El smoke local usa `APP_ENV=production` y un origen HTTPS ficticio. El borde TLS se simula mediante la cabecera reenviada en loopback. Comprueba registro 201/409, autenticación administrativa 201, consulta de cuentas 200, rechazo sin sesión 401, rechazo de ciudadano en administración 403, origen ajeno y cabeceras falsas 403, rechazo del canal móvil restringido 403 y persistencia de auditoría. La retirada por SIGTERM deja cerrados los puertos de ambos procesos. Los secretos ficticios se generaron en memoria y se omitieron de las evidencias.

La suite backend emite una advertencia de obsolescencia de Starlette sobre su uso de httpx. La compatibilidad se conservó durante esta entrega.

Producción mantiene pendientes el despliegue y HTTPS reales de Render, el enlace TLS `verify-full` entre Render y Supabase, la configuración y prueba del rol de aplicación, la carga/descarga privada de Storage, la llamada real de Gemini, los secretos y ejecuciones programadas del evaluador, y la aceptación física de la APK y D15. Los resultados locales permiten revisar la preparación y sus correcciones. La aceptación operacional requiere las evidencias de esos entornos.
