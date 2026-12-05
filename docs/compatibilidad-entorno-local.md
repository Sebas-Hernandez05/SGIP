# Compatibilidad y seguridad de las dependencias de SGIP

Evaluación del 29 de noviembre de 2026 sobre `develop` en `7ef296c`. La instrucción 01.1 conserva los manifiestos y lockfiles. Las versiones propuestas se comprobaron en el registro npm o en las notas oficiales. Su instalación y validación corresponden a una entrega de mantenimiento.

## Compatibilidad con Expo SDK 57

`expo install --check` devolvió código 1 por siete diferencias entre el lockfile y la matriz consultada del SDK 57. En la verificación de la instrucción 01.1 pasaron el lint, los tipos, cuatro pruebas del servicio, las exportaciones del cliente Expo a web y Android y el registro desde Expo web. Metro sirvió el bundle Android con HTTP 200. [Documentación de Expo SDK 57](https://docs.expo.dev/versions/v57.0.0/) · [Guía de actualización de Expo](https://docs.expo.dev/workflow/upgrading-expo-sdk-walkthrough/)

| Paquete | Versión fijada | Candidato SDK 57 | Alcance comprobado y validación del cambio |
| --- | --- | --- | --- |
| `expo` | `57.0.24` | `57.0.34` | El runtime aparece en Android y `expo` resuelve CLI y Metro. El candidato declara CLI 57.0.35 o posterior dentro de su rango. Verificar arranque, exportaciones y reconexión del dispositivo. |
| `expo-router` | `57.0.22` | `57.0.32` | Punto de entrada y navegación de la aplicación. El candidato requiere `expo-linking ^57.0.14` y `expo-constants ^57.0.25` como pares. Verificar arranque, navegación, enlaces entrantes y formulario. |
| `expo-linking` | `57.0.10` | `57.0.14` | Presente en el bundle Android. El proyecto declara el esquema `mobile`. Verificar el despacho y la recuperación al abrir enlaces válidos en navegador y Android. |
| `expo-constants` | `57.0.19` | `57.0.25` | Presente en el bundle Android y en el contrato entre paquetes de Router. Verificar que el arranque y la configuración del entorno sigan funcionando con Expo Go. |
| `@expo/ui` | `57.0.19` | `57.0.26` | Presente en el bundle Android por la cadena de Expo. El formulario de registro usa componentes de React Native. Verificar inicialización y navegación nativa con el SDK correspondiente. |
| `expo-glass-effect` | `57.0.3` | `57.0.5` | Presente en el bundle Android. El código propio de registro carece de referencias directas al paquete. Verificar renderizado de las rutas nativas afectadas por la actualización de Router. |
| `expo-splash-screen` | `57.0.9` | `57.0.12` | El config plugin aparece en `app.json` y hay una importación en un componente auxiliar. Verificar el arranque en frío en el dispositivo y el paso a la pantalla inicial. |

La actualización compatible propuesta alinea los siete paquetes en SDK 57 y mantiene las versiones de React y React Native que valide esa matriz. La documentación de Expo recomienda verificar la compatibilidad de los paquetes en conjunto. La prueba en Android físico queda pendiente para RF-002. [Validación de dependencias con Expo CLI](https://docs.expo.dev/more/expo-cli/#dependency-validation)

## Auditoría y alcance

`npm audit --json` y `npm audit --omit=dev --json` devolvieron los siguientes resultados para el árbol instalado. npm cuenta paquetes afectados y cadenas de dependencia. Expo declara herramientas de desarrollo bajo dependencias de ejecución, por lo que `--omit=dev` por sí solo no indica qué módulos llegan al dispositivo.

| Proyecto | Árbol completo | `--omit=dev` |
| --- | --- | --- |
| Web | 2 altas, código 1 | 0, código 0 |
| Móvil | 22 paquetes, 1 crítico, 7 altos y 14 moderados, código 1 | 17 paquetes, 1 crítico, 7 altos y 9 moderados, código 1 |

Se contrastaron `npm ls`, los manifiestos instalados, el código de registro y los mapas de fuentes de tres exportaciones de diagnóstico que terminaron con código 0. Vite produjo 13 entradas de fuentes, Expo web 1.196 y Hermes Android 1.575. `query-string` y `decode-uri-component` aparecen en los dos mapas de Expo. En ninguno de los tres se encontraron `vite`, `source-map-js`, `shell-quote`, `react-devtools-core`, `node-forge`, `zod`, `glob`, `minimatch`, `xcode` ni `uuid`. Los mapas indican presencia en esos artefactos. La aplicación también tiene rutas de inicialización y herramientas propias de cada plataforma. El alcance indicado es estático.

| Hallazgo | Alcance en SGIP | Corrección propuesta |
| --- | --- | --- |
| Web, `vite@8.3.0` | Servidor y herramientas de desarrollo. Es una dependencia de desarrollo y no aparece en el cliente web compilado. | Mover Vite a `8.3.3`, dentro de la rama 8.3 y del peer de `@vitejs/plugin-react`. Los seis rangos del informe revisado terminan en 8.3.2. [Vite 8.3.3](https://github.com/vitejs/vite/releases/tag/v8.3.3) |
| Web y móvil, `source-map-js@1.2.1` | Llega por PostCSS a Vite y Metro. Su procesamiento de mapas pertenece a compilación y desarrollo. | Resolver `1.2.2` en las dos cadenas afectadas. Satisface `^1.2.1` de PostCSS. [Aviso y parche](https://github.com/advisories/GHSA-68fv-2mgg-jv7q) |
| Móvil, `shell-quote@1.10.0` crítico | Llega por `react-native → react-devtools-core`. React Native activa su infraestructura de DevTools bajo `__DEV__`. El mapa Android de publicación carece de esta cadena. Es un hallazgo de las herramientas que se ejecutan en el equipo de desarrollo. | Priorizar `1.11.0` en esa cadena. Satisface `^1.6.1` de `react-devtools-core`. Verificar arranque y conexión de DevTools. [Aviso del mantenedor](https://github.com/ljharb/shell-quote/security/advisories/GHSA-pqg4-j6r4-53mv) |
| Móvil, `expo-router → query-string@7.1.3 → decode-uri-component@0.2.2` | Los dos últimos módulos aparecen en Expo web y Android. Router usa la navegación basada en URL y puede recibir enlaces externos. El formulario transmite nombre, correo y contraseña como JSON a FastAPI. El alcance que requiere remediación es el procesamiento de URL del cliente. | `expo-router@57.0.32` mantiene `query-string ^7.1.3`. El decodificador corregido `0.5.1` es ESM y `query-string@7.1.3` espera un módulo invocable por `require` y declara `^0.2.2`. Buscar un parche retroportado para SDK 57 o evaluar una adaptación específica con pruebas de carga y navegación. El cambio mayor de Router sugerido por npm requiere aprobación aparte. [Aviso y parche del decodificador](https://github.com/advisories/GHSA-qr28-fpjm-wq7f) |
| Móvil, `node-forge@1.4.0` | Herramientas de firma y certificados de Expo CLI. La API y el formulario no reciben esa cadena. | Resolver `1.4.3` en las dependencias de CLI y certificados, ambas con rango `^1.3.3`. Ejecutar Metro, las exportaciones y el flujo local de firma si aplica. [Correcciones publicadas de node-forge](https://github.com/digitalbazaar/forge/releases/tag/v1.4.3) |
| Móvil, `zod@3.25.76` | Expo CLI lo trae en su árbol instalado y `eslint-plugin-react-hooks` lo usa al analizar código. Su uso observado es de herramientas. | Con Expo 57.0.34, la candidata CLI 57.0.35 ya no declara Zod. Evaluar `4.6.6` en la cadena del linter, cuyo rango declara compatibilidad con 3 y 4. Validar lint y revisar el árbol completo antes de retirar este hallazgo. [Zod 4.6.6](https://github.com/colinhacks/zod/releases/tag/v4.6.6) |
| Móvil, `glob` y `minimatch` | Descubrimiento de archivos de configuración, Metro, fingerprint y análisis TypeScript de ESLint. | Empezar por las versiones de CLI y configuración que llegan con Expo 57.0.34 y declaran `glob ^14.0.3`. `glob@14.0.3` declara `minimatch ^11.0.2`. Fingerprint 0.20.17, la última versión estable verificada en su rango, aún declara `minimatch ^10.2.6`. Su remediación queda pendiente de un parche soportado en esa rama o en el paquete padre. [glob 14.0.2](https://github.com/isaacs/node-glob/releases/tag/v14.0.2) · [minimatch 11.0.1](https://github.com/isaacs/minimatch/releases/tag/v11.0.1) |
| Móvil, `xcode → uuid@7.0.3` | Herramientas que generan o modifican el proyecto iOS. Fuera de la ejecución de registro y de la validación Android. | `@expo/config-plugins@57.0.13` usa `xcode ^4.0.0`. `xcode@4.0.0` ya no declara `uuid`. Confirmar la resolución y verificar la configuración iOS antes de usar ese flujo. La versión corregida del aviso de `uuid` es 11.1.1. [Aviso de uuid](https://github.com/advisories/GHSA-w5hq-g745-h8pq) |
| Backend, `pytest==8.3.5` | Dependencia de pruebas. El aviso de directorios temporales aplica a entornos Unix y la validación de la instrucción 01.1 corrió en Windows. Conviene corregirlo para QA en Unix. | Probar `pytest 9.0.3` en una entrega acotada y ejecutar el backend con PostgreSQL real en Windows y Unix. [Notas del mantenedor y CVE-2025-71176](https://github.com/pytest-dev/pytest/releases/tag/9.0.3) |

Las 14 entradas moderadas del informe móvil se agrupan así:

- Nueve continúan con `--omit=dev`. `@expo/config`, `@expo/config-plugins`, `@expo/fingerprint`, `@expo/metro-config` y `expo` heredan hallazgos del árbol de herramientas. Las otras cuatro entradas son `glob`, `minimatch`, `xcode` y `uuid`. El parche de Expo SDK 57 mejora la ruta desde configuración y CLI. Sigue pendiente resolver el rango de `minimatch` de fingerprint y confirmar el árbol final de configuración iOS.
- Las cinco entradas adicionales pertenecen a ESLint. `@typescript-eslint/eslint-plugin`, `parser`, `type-utils` y `utils` arrastran `typescript-estree@8.72.1`, que usa `minimatch@10.2.6`. `eslint-config-expo@57.0.2` permite actualizar parser y plugin juntos a `8.74.0`. Esta versión de `typescript-estree` declara `minimatch ^11.0.1`. Verificar que la resolución efectiva alinee el grupo y que lint siga pasando.
- `brace-expansion`, `flatted` y `yaml` no aparecen como paquetes afectados en ninguno de los cuatro informes actuales.

## Entrega de mantenimiento propuesta

1. Resolver los parches compatibles de Vite, PostCSS, DevTools y certificados. Revisar el diff del lockfile y comprobar cada versión efectiva con `npm ls`.
2. Alinear los siete paquetes de Expo como unidad, dentro de SDK 57. Confirmar el árbol que resuelve la CLI y separar cualquier cambio obligatorio en Router, fingerprint o ESLint que exceda los rangos existentes.
3. Repetir `npm ci`, la auditoría completa y con `--omit=dev`, lint y tipos, exportaciones web y Android, y registro con PostgreSQL. Incluir enlaces y navegación en la validación de la ruta de Router. Ejecutar la comprobación en Android físico durante RF-002 y registrar el resultado.

Las versiones candidatas se validaron como publicadas y se contrastaron con los rangos declarados. La remediación queda abierta hasta verificar el árbol resuelto y sus regresiones.
