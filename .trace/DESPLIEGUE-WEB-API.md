# Despliegue paralelo web/API

02/12/2026. Rama `entrega/despliegue-web-api`. Base aprobada de 13.1:
`9704b42b8a2ddbbba9d2b09e9e3e3f8050cfb740`. `develop` remoto verificado en
`8891bc6750b5420bf644d02c8f02a82e20f4faa9`. Worktree independiente creado
mediante Codex. El checkout antiguo conserva sus cambios locales.

## Fuentes y alcance

- [Proyecto Notion](https://app.notion.com/p/3de14e04c5cb8030af75c0a1fcb134e1), lectura 02/12/2026. El alcance actual ya indica Android mediante APK firmado.
- [Seguimiento de seguridad y entregas](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5), lectura y actualización 02/12/2026. Se conservan antecedentes y se añaden resultados verificados.
- [Base 13.1](https://github.com/Sebas-Hernandez05/SGIP/tree/9704b42b8a2ddbbba9d2b09e9e3e3f8050cfb740), `AGENTS.md`, guía de orquestación y [guía de producción](../docs/despliegue-produccion.md).
- Instrucción expresa del responsable para despliegue paralelo, recursos gratuitos, Android exclusivo y conservación de huella/aprobación/publicación.

La compilación y la implementación nativa D15 de 13.2.1 corresponden al otro
agente. Esta entrega conserva `mobile/`, sus dependencias y los contratos D15.
No ejecutó compilación ni exportación Android.

## Coordinación

| Tarea | Responsable | Rutas | Resultado |
| --- | --- | --- | --- |
| Render y procesos | render_web_api | render.yaml, iniciar_render.py, servidor web y sus pruebas | Supervisor, salud accesible, cierre ordenado y archivos estáticos confinados |
| Datos y job | datos_cron_prod | migrar_bd.py, sus pruebas, workflow y docs/sql | Migraciones atómicas, cron con CA y roles/RLS verificados |
| Calidad | qa_web_api | evidencias de esta entrega | Regresión, seguridad local y smoke integrado |
| Integración y proveedores | coordinador | docs, README, Notion y Supabase | Esquema remoto aplicado, seguimiento y lista APK preparados |

Se mantiene el contrato HTTP de negocio, HMAC web, sesiones, autorización y
revisión humana de IA. El supervisor usa API en loopback, Node en el puerto de
Render y confianza proxy limitada a loopback. El migrador registra DDL y versión
en la misma transacción. El rol cron solo lee columnas necesarias y crea alertas.

## Pruebas locales

Árbol final revisado con Python 3.13.18, Node 24.22.3 y PostgreSQL 16.16 nativo.

| Evidencia | Resultado |
| --- | --- |
| [Backend](evidence/despliegue-web-api/backend-qa.txt) | 102/102, cero omitidas |
| [Scripts](evidence/despliegue-web-api/scripts-qa.txt) | 20/20, incluido migrador concurrente/atómico y supervisor |
| [Render/web](evidence/despliegue-web-api/render-local.txt) | 4/4 BFF/servidor, lint, build y esquema oficial Blueprint aprobados |
| [Smoke integrado](evidence/despliegue-web-api/render-smoke-local.txt) | Registro 201/409, login HMAC y cookie, roles, origen falso, denegación móvil y cierre de procesos |
| [Permisos](evidence/despliegue-web-api/datos-permisos-local.txt) | RLS, anon/authenticated denegados, roles API/cron, trigger e idempotencia |
| [Calidad](evidence/despliegue-web-api/calidad.md) | Preparación local conforme, aceptación operacional pendiente |

El smoke simula localmente el borde TLS de Render. No constituye una conexión
HTTPS externa verificada ni sustituye la aceptación física Android. Una advertencia
de obsolescencia Starlette/httpx permanece en la suite.

## Operaciones reales externas

[Supabase remoto](evidence/despliegue-web-api/supabase-remoto.txt): proyecto SGIP
`vtzjaofdvbjmvcfjwyud`, organización free. `public` vacío antes de aplicar, 001–012
aprobadas instaladas con tracking y endurecimiento dentro de una transacción.
35 tablas con RLS, cero permisos públicos de negocio. El bucket sigue privado y
conserva sus cinco objetos anteriores. Roles privados creados sin contraseña.
Advisor posterior sin avisos. No se eliminaron objetos o datos previos.

URL del proyecto Supabase: https://vtzjaofdvbjmvcfjwyud.supabase.co.
Esta es la URL del proveedor privado; la URL pública de SGIP todavía está pendiente.

Render continúa con `USER_NOT_LOGGED_IN` al consultar workspaces. El navegador
también rechazó acceso al dashboard por permiso de origen; se continuó con el
conector y preparación local. No se creó servicio Render ni se contrató recurso.

## Dependencias pendientes

1. Conectar Render y confirmar workspace, servicios existentes y cuota gratuita.
2. Cargar CA oficial, credenciales privadas dedicadas de sgip_api/sgip_cron,
   Storage y Gemini gratuito. No se rotaron claves compartidas. La conexión
   Render–Supabase debe probar verify-full y hostname real.
3. Revisar diff y aceptar la huella intermedia para commit/push. La nueva rama
   sigue local; Render necesita el código aprobado publicado antes de desplegarlo.
4. Verificar web de producción, Gemini real, Storage real y operaciones críticas
   con cuentas ficticias, evitando atribuirles las pruebas locales.
5. Configurar secretos/flag Actions y probar CLI manual e idempotencia. Tras
   incorporar el workflow a default por integración aprobada, probar dispatch y
   dos ejecuciones programadas. Repositorio público y default branch develop verificados.
6. Recibir APK y contrato nativo implementado por 13.2.1, coordinar integración y
   ejecutar la [lista final Android](../docs/despliegue-produccion.md#pruebas-finales-al-recibir-la-apk-android).

Notion refleja estas dependencias y el alcance exclusivo de Android. Los cambios
de publicación y el PR a develop siguen sujetos a las aprobaciones de la entrega.
