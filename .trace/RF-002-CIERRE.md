# RF-002 · Registro y autenticación

Fecha 29/11/2026. Rama `entrega/rf-002-cierre` desde `develop` en
`7ef296c71d18fc6fee5da31fedb1ba085c7635b6`.

## Estado inicial y decisiones

RF-001 estaba aprobado y publicado en el [PR #2](https://github.com/Sebas-Hernandez05/SGIP/pull/2).
El [PR #3](https://github.com/Sebas-Hernandez05/SGIP/pull/3) de RF-002
contenía su planificación. Se confirmó que el worktree local de RF-002 no
se podía recuperar. El responsable autorizó completar solo la
funcionalidad faltante desde `develop`, conservar RF-001 y probar los roles
restringidos en QA. Las 51 pruebas históricas se conservaron como
antecedente.

Fuentes consultadas el 29/11/2026. [RF-002 y restricciones RR-08/09/10](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e) ·
[CU-02](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8) ·
[Modelo y pantallas UIW-02 y UIM-01](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a) ·
[D03 y D13–D16 en Seguridad y Base del Sistema](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5) ·
[Atlas HTML](../ref/SGIP-Mockups.html)

## Alcance entregado

| Tarea | Responsable | Resultado |
| --- | --- | --- |
| RF002-00 | Coordinación | [Contrato HTTP y regla de QA](../docs/contrato-rf-002.md). Ocho horas de vigencia, treinta minutos de inactividad y cierre de la sesión presentada. |
| RF002-01 | Coordinación y calidad | Migración `002` transaccional. Conserva UUID, nombre, correo, hashes scrypt, estado, fecha de alta y auditoría de RF-001. |
| RF002-02/03 | Backend | Verificación scrypt, sesión opaca única, reemplazo atómico y denegación de roles restringidos fuera de QA. |
| RF002-04 | Web | UIW-02 con cookie protegida, restauración y cierre real por la API. Ajuste de límites Unicode en registro. |
| RF002-05 | Móvil | UIM-01 con Expo Router, token en SecureStore nativo y cookie en Expo web. Ajuste de límites Unicode en registro. |
| RF002-06 | Calidad y coordinación | Pruebas de PostgreSQL, clientes y API real. La evidencia distingue navegador, bundle Android y dispositivo físico. |

## Pruebas nuevas

La integración se probó en Windows con Python 3.13.17, PostgreSQL 16.16,
Node.js 24.21.0 y npm 11.19.0. La API, Vite y Metro se ejecutaron en loopback.
Las pruebas físicas usan una cuenta ficticia y conexión USB por ADB.

| Criterio | Entorno y resultado |
| --- | --- |
| Backend RF-001 y RF-002 | `python -B -m pytest -q -p no:cacheprovider`, PostgreSQL 16.16, Python 3.13.17, base desechable eliminada. Calidad informó 38 aprobadas, 0 omitidas y 1 aviso de deprecación. Se colectaron 22 de RF-001 y 16 de RF-002. |
| Roles, concurrencia y accesos no autorizados | La suite de PostgreSQL cubrió credenciales erróneas e inactividad, tokens alterados, expiración e inactividad, origen, roles y canal QA, dos admisiones simultáneas, fallo de reemplazo con rollback y cierre tardío. |
| Evolución de datos | Suite en base vacía, actualización desde 001 y reversión 002 que falla de forma transaccional si existen cuentas que no admite el esquema anterior. Un respaldo y restauración con `pg_dump` y `pg_restore` en bases desechables conservó sin diferencias los registros de ciudadanía, auditoría y sesión. |
| Web | `npm run lint` y `npm run build` con URL HTTPS ficticia, ambos código 0. Edge verificó expiración de interfaz sin sondeo, orden con Tab, envío con Enter, foco en la alerta, estados de carga y recuperación tras un fallo de red simulado. |
| Web y Expo web con la API real | Edge contra FastAPI y PostgreSQL local. Alta Unicode `201` en ambos clientes, sin cookie ni sesión automática. En web, credencial inválida `401`, inicio `201`, cookie protegida y reanudación `200`. En Expo web, inicio `201`, cierre `204` y nuevo inicio `201` con revocación de la sesión web anterior (`401`). PostgreSQL confirmó los nombres Unicode, una fila de auditoría por alta y los estados de sesión esperados. |
| Móvil | Lint y `tsc --noEmit`, ambos código 0. 11 pruebas unitarias (4 de registro y 7 de sesión, con almacenamiento simulado). Se añadió `expo-secure-store@57.0.4` según SDK 57. Ambas exportaciones, Android y web, finalizaron con código 0. El manifiesto Android indicó SDK 57.0.0 y el servidor Expo entregó el bundle nativo con HTTP `200`. |
| Dispositivo Android | Android 17, Expo Go 57.0.9 y ADB por USB. FastAPI registró alta `201` e ingreso `201`. Se cerró el proceso de Expo Go con `adb shell am force-stop`, se abrió `/ingresar` en un proceso nuevo y la API respondió `200` sin nuevo inicio. PostgreSQL confirmó la actividad de la misma sesión móvil y su reemplazo al abrir una sesión web (`201`). Al regresar a la app, la API rechazó el token reemplazado (`401`) y reapareció el formulario de ingreso. El responsable volvió a ingresar (`201`) y cerró la sesión (`204`). Expo Go volvió al formulario en un nuevo proceso sin consultar una sesión previa. PostgreSQL confirmó que la cuenta de prueba terminó sin sesiones abiertas. `uiautomator dump` confirmó campos, etiquetas y controles del formulario en el árbol de accesibilidad. |
| TalkBack en Android físico | El 29/11/2026 el responsable confirmó en la pantalla «Ingresar» el anuncio audible de «Correo electrónico», «Contraseña», «Mostrar contraseña» e «Ingresar». Comprobación manual aprobada por el responsable. |
| Herramientas | 6 pruebas del script de entrega y 5 pruebas del servidor HTTP de QA, todas aprobadas. |

## Pendientes operativos

- Canal operativo de funcionario, cuadrilla y administrador. El entorno de QA valida la matriz con prueba de canal de servidor.
- Las condiciones operativas de TLS, carga y dispositivos de D16 quedan por acordar.
