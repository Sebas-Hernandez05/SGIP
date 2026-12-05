# Integración de despliegue web/API y Android 13.2.1

02/12/2026. Rama `entrega/despliegue-web-api`. Padres de la integración preparada:
`e3d1db4577730f08703657c60740f3967cb10945` y
`0c29c95071f05fadc2a94ebee0e36bba59796393`.

El responsable aprobó la huella
`32abcab4d3bff95f5f3ea2a2ab7120dea6901a5cf5826e597779c95759e3edf7`.
Se cotejaron índice, diff y patrones de secretos. `scripts/entrega.py commit`
creó el primer padre, publicado en la rama de entrega y confirmado por GitHub.
La integración posterior sigue pendiente de su propia huella y aprobación.

## Fuentes y coordinación

- [13.2.1 publicada por el agente principal](https://github.com/Sebas-Hernandez05/SGIP/commit/0c29c95071f05fadc2a94ebee0e36bba59796393).
- [Entrega web/API aprobada](https://github.com/Sebas-Hernandez05/SGIP/commit/e3d1db4577730f08703657c60740f3967cb10945).
- [Seguimiento Notion](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5), leído y actualizado el 02/12/2026.
- [Guía de producción actualizada](../docs/despliegue-produccion.md).

Se resolvieron tres conflictos documentales en README, guía y matriz. El árbol
`mobile/` y las dos migraciones 013 coinciden exactamente con el segundo padre.
El agente principal conserva el artefacto firmado y su módulo nativo. Se comunicó
al responsable el origen HTTPS asignado para coordinar la APK final.

El coordinador integró y revisó seguridad; datos_cron_prod preparó permisos,
respaldo y actualización 013; render_web_api preparó CA pública y supervisor;
qa_web_api verificó las regresiones y el transporte PoP. La revisión preserva
los endpoints, payloads, cabeceras, sesiones y la vinculación al dispositivo.

## Resultados locales

| Área | Evidencia | Resultado |
| --- | --- | --- |
| Backend, Python 3.13.18 y PostgreSQL 16.16 nativo | `integracion-013-backend-qa.txt` | 109 aprobadas, cero omitidas, 23,56 s |
| Scripts, PostgreSQL desechable | `integracion-013-scripts-qa.txt` | 22 aprobadas, cero omitidas, 21,077 s |
| Web, Node 24.22.3 | `integracion-013-web.txt`, `render-local.txt` | Lint, build y 5 BFF/servidor aprobados; Blueprint válido |
| Actualización 013 y roles | `integracion-013-datos.txt` | Instalación, upgrade con datos, down/reapply, RLS, acceso mínimo y cron anterior aprobados |
| Transporte D15 | `integracion-013-transporte-seguridad.txt` | Dispositivo/PoP, query y cuerpo preservados; cabeceras web internas saneadas |
| Revisión de calidad | `integracion-013-calidad.txt` | Preparación local revisada, aceptación operacional pendiente |

Las evidencias están en `evidence/despliegue-web-api/`. La advertencia de
obsolescencia Starlette/httpx queda registrada. El `.gitignore` Android recibido
conserva una línea vacía final, única advertencia de `git diff --cached --check`.
El diff de nuestras rutas está limpio; se conserva el contenido móvil del autor.

## Revisión de certificados Android

El verificador entrante comprobaba firmas encadenadas sin una validación completa
de la ruta. La preparación añade PolicyBuilder/Store de PyCA cryptography 51.0.0,
CA, KeyUsage, profundidad y vigencias. Se coteja primero la raíz oficial, se
valida la ruta presentada y se rechaza la reutilización de CRL vencida cuando
falla su actualización. Se retiraron dos constantes de huellas sin uso.

Los seis casos estándares nuevos cubren ruta válida y rechazo de CA inválida,
uso de firma incorrecto, exceso de profundidad, expiración y CRL vencida. La
extensión confiable más cercana a la raíz debe corresponder a la clave hoja
vinculada a PoP. Esta condición es más estricta que otras cadenas admitidas por
Android y requiere revalidación física con la cadena original del Moto y su APK.
La prueba de sesiones sustituye el verificador; su aprobación no acredita la
validación física. El canal Android permanece pendiente de esa aceptación.

## Operaciones reales externas

- Render: usuario confirmó `My Workspace` (`tea-dc894o6k1f9s73817na0`). Servicio
  `srv-dc89daijnfac73e7mar0`, región Oregon, plan `free`, despliegue automático
  apagado y rama de entrega propia. La web y salud de `e3d1db4` respondieron 200
  por HTTPS con certificado y hostname válidos. Sin sesión401 y origen ajeno403.
  Evidencia `integracion-013-render-remoto.txt`.
  URL asignada: https://sgip-web-api.onrender.com.
- Se cargaron mediante el conector autorizado el secreto HMAC dedicado, los
  orígenes, DATABASE_URL y claves dedicadas de Storage/Gemini. Los valores se
  mantienen en Render y carpeta privada local 0700 con archivos 0600, fuera de Git.
- La CA pública oficial Supabase Root2021 se obtuvo del enlace del panel del
  proyecto, se verificó su huella DER y se versionó para el próximo despliegue.
  El supervisor resuelve la ruta relativa antes de iniciar sus hijos. La versión
  que sigue en Render aún usa la configuración anterior de CA.
- [Respaldo y CLI reales](evidence/despliegue-web-api/integracion-013-backup.txt):
  PostgreSQL17.12 remoto, TLS verify-full por Session Pooler con roles dedicados.
  Respaldo privado de 34 tablas, una fila y dos secuencias; restauración validada
  en PostgreSQL17.12 temporal, con comparación de datos, constraints, índices,
  RLS, políticas y vistas. El tracking conserva 001–012. 013 está preparada.
- El evaluador del SHA aprobado e3d1db4 pasó dos ejecuciones reales con rol cron,
  CA y verify-full. Ambas detectaron cero órdenes y crearon cero notificaciones.
  El caso con avisos e idempotencia tiene evidencia local con datos ficticios.
- [Proveedores reales](evidence/despliegue-web-api/integracion-013-proveedores.txt):
  Gemini gratuito devolvió clasificación válida sobre descripción ficticia sin
  datos personales. Storage privado permitió alta y descarga de PNG idéntico y
  denegó ruta pública. El objeto nuevo de QA se conserva junto a los cinco previos.
  Estas llamadas usaron el cliente backend local y los proveedores reales.

## Aplicación preparada de 013

Tras aceptar y publicar esta integración, revalidar estado remoto y respaldo.
Aplicar el cuerpo original de 013, su fila de esquema_migraciones y el SQL de RLS
y privilegios de las tres tablas nuevas en una única transacción del propietario,
con bloqueo del migrador. Verificar filas, constraints, FK de sesión, permisos
API y denegación de anon/authenticated/cron antes de habilitar el canal nativo.
Conservar el respaldo probado. La reversión queda limitada a base desechable o
procedimiento explícito de recuperación aprobado.

## Dependencias para aceptación operacional

1. Aprobar la nueva huella de integración, publicar sus dos padres y desplegar el
   SHA aprobado con PGSSLROOTCERT apuntando a la CA pública versionada.
2. Verificar desde Render el enlace TLS y el flujo web real completo de roles,
   persistencia, evidencias y propuesta/revisión de IA.
3. Coordinar con el agente principal el origen definitivo y la revalidación de su
   cadena física con el endurecimiento del verificador, manteniendo el APK existente.
4. Configurar el secreto del cron y realizar su publicación e integración
   autorizadas. GitHub exige el workflow en default para dispatch/schedule.
5. Confirmar los consumidores de las claves anteriores y coordinar su sustitución
   antes de revocarlas. Se aprovisionaron credenciales dedicadas para esta entrega.
6. Completar las pruebas de aceptación física de campo y medir disponibilidad en
   producción. La aceptación del código preparado conserva esos pendientes.

No se realizó integración a develop o main. El backend y los proveedores reales
conservan el alcance de cada prueba registrado, y la aceptación funcional final
continúa pendiente.
