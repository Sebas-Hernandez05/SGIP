# SGIP · Candidata v1.0.0

## Base y fuentes

- Base de la candidata `4c037ec4c22668c42912d967bfcf2529ed7d966d`. Segundo padre preparado `b599a92b2f8acb59912720b3ee520ac43121613d`.
- La base contiene `develop` (`8891bc6`) y los despliegues `0c29c95` y `4baebb6`. La documentación de `b599a92` se incorporó mediante una integración local pendiente de aprobación.
- [Proyecto](https://app.notion.com/p/3de14e04c5cb8030af75c0a1fcb134e1), [requerimientos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e), [modelos y diagramas](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a), [casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8) y [seguridad](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5), consultados el 3 de diciembre de 2026.
- Alcance ratificado Web y Android. La revisión cubrió 59 RF, 18 RNF, 10 RR, 2 RN y 14 RS. La [matriz](../docs/matriz-trazabilidad-sgip.md) conserva las conciliaciones de numeración y el modelo documental como referencia lógica.

## Verificaciones

| Área | Entorno y resultado |
| --- | --- |
| APK | 101.599.433 bytes, SHA-256 `41e57e6340de500e40f55ebeae34f849b5f95d8d69b0038ef3ce4db3053bc02d`. Android SDK Build Tools verificó paquete `com.sgip.pereira.movil`, versión `1.0.0`, firma v2/v3 y URL de Render en el bundle. El código móvil, backend en ejecución y BFF del candidato coinciden con el despliegue aceptado. |
| Backend y scripts | Linux aarch64, Python 3.13.5, PostgreSQL 16.16 desechable y Node 24.22.3. `python -m pytest -q` desde backend, 109 aprobadas. `python -B -m unittest discover -s scripts/tests -v`, 22 aprobadas. El supervisor conserva la prueba real de SIGTERM. |
| Windows | Antigravity validó el mismo parche SHA-256 `5e0e5b301f2786fedd69860107e265c5205c13a8ad2b76ede3e694810ca0a2f7` sobre `4baebb6` con Python 3.13.17. 22 de 22 pruebas de scripts y salida 0. La CI candidata incluye la prueba del supervisor en Windows. |
| macOS | Node 24.22.3. Web `npm ci`, lint, build y 5 de 5 BFF. Móvil `npm ci`, lint, TypeScript y 16 de 16. Python 3.14.7, 3 de 3 pruebas del supervisor. |
| Dependencias | `pip-audit` sin hallazgos para backend. `npm audit --omit=dev` sin hallazgos para web. Móvil con tres moderadas transitivas, sin altas o críticas. Los lockfiles permanecen iguales al SHA aceptado. |
| Producción | Render Free en `4baebb6`, automático apagado, web/salud 200. Supabase 13 migraciones, RLS en 38 tablas, TLS `verify-full`, Storage privado y Gemini real. Las dos claves anteriores fueron revocadas con autorización. Web, salud, bucket privado y generación ficticia de Gemini respondieron tras la retirada. Evaluador manual idempotente registrado y ejecución programada desactivada. |
| Aceptación | PA-01 y PA-02 comprobados en producción. PA-03 y PA-04 documentados en el [acta](ACEPTACION-PRODUCCION-13.3.2.md). Prueba física por Wi-Fi sin USB, Metro, Expo Go ni servidores locales. PA-05 parcial. |

## Decisiones pendientes

- RNF-08 permanece pendiente de medición sostenida. RNF-09 queda parcial. La recuperación en frío requirió 32,281 s y tres respuestas HTTP 503.
- La APK permanece fuera de Git. La inspección de sus bibliotecas nativas encontró rutas de compilación con el nombre corto del perfil Windows. La distribución pública del binario actual requiere resolver ese hallazgo antes de la Release.
- La limpieza de la aceptación debe delimitar el reporte y la orden, sus objetos privados y las cinco cuentas ficticias. La desactivación conserva el historial. La API administrativa cubre cuatro cuentas (dos ciudadanas, un funcionario y un integrante de cuadrilla). La cuenta administradora necesita procedimiento separado con un administrador operativo confirmado. Las eliminaciones requieren aprobación del alcance, respaldo y validación del grafo.
- Ningún merge hacia `develop` o `main`, despliegue, tag o Release forma parte de la preparación local. Véase el [procedimiento de publicación](../docs/notas-lanzamiento-v1.0.0.md#publicación-tras-aprobación).
