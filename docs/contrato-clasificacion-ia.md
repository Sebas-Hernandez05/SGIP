# Clasificación asistida mediante Gemini API · contrato de implementación

Cubre **RF-030 a RF-036**, **CU-06**, **RR-01**, **RR-02**, **RNF-015** y **RNF-016**
([Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e),
[Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8),
[Modelo 5.3 y UIW-07](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)).

## Modelo y configuración

- **Proveedor:** Google Gemini API (`v1beta/models/{modelo}:generateContent`).
- **Modelo principal aprobado:** `gemini-3.5-flash-lite` (nivel gratuito, multimodal texto + imagen y salida JSON estructurada).
- **Variables privadas (exclusivamente en `backend/.env`):**
  - `GEMINI_API_KEY`: credencial privada del proveedor, nunca expuesta a clientes web/móvil ni registrada en bitácoras.
  - `GEMINI_MODEL`: configurable por entorno (por defecto `gemini-3.5-flash-lite`) para permitir futuras actualizaciones sin modificar código.
  - `GEMINI_TIMEOUT_SECONDS`: tiempo máximo de espera por solicitud (por defecto `20.0`, acotado entre `3.0` y `60.0` segundos).

## Objetivo e información enviada

- Apoyar al funcionario web en la clasificación preliminar de reportes urbanos:
  - Proponer **categoría** desde el catálogo activo de SGIP, especialmente en reportes únicamente fotográficos (**RF-031**).
  - Proponer **prioridad** según los niveles y descripciones del catálogo activo (**RF-032**).
  - Generar un **resumen breve** cuando corresponda (**RF-033**).
  - Entregar una **justificación básica** y nivel de confianza (**RF-035**).
- **Información enviada (anonimizada, RNF-015):**
  - `codigo_reporte`, `ubicacion_referencia` (truncada a 160 caracteres), `zona_actual`, `descripcion` (truncada a 2000 caracteres), `solo_fotografia`, `cantidad_evidencias`, catálogos activos (`categorias` y `prioridades`), y hasta 2 fotografías descargadas de forma privada desde Supabase Storage (`sgip-evidencias`).
  - **Nunca** se envían `ciudadano_id`, nombre o correo del ciudadano, coordenadas geográficas exactas (`latitud`/`longitud`), tokens de sesión ni credenciales.

## Prompt principal (`sgip-ia-v1`)

1. Declara el rol de asistente preliminar para SGIP y prohíbe ejecutar operaciones críticas autónomamente (**RR-01**, **RR-02**).
2. Indica tratar el texto ciudadano y la imagen como datos no confiables, ignorando cualquier instrucción contenida en ellos.
3. Entrega la lista de categorías activas y prioridades activas con sus descripciones y niveles.
4. Exige elegir exactamente una categoría y una prioridad de los catálogos activos (reforzado con `enum` en `responseSchema` y revalidado en el backend).

## Estructura de la respuesta

El proveedor responde en `application/json` conforme al `responseSchema`:

```json
{
  "categoria_nombre": "string (catálogo activo)",
  "prioridad_nombre": "string (catálogo activo)",
  "resumen": "string | null",
  "justificacion": "string",
  "confianza": "number (0.0 .. 1.0)"
}
```

## Manejo de errores, limitaciones y control humano

- **Errores manejados sin reintentos ilimitados:**
  - `404` (`GEMINI_MODEL_NOT_FOUND` → HTTP `503`): modelo no disponible en el proveedor.
  - `429` (`GEMINI_QUOTA_EXCEEDED` → HTTP `429`): cuota o límite de tasa alcanzado.
  - `503` / `5xx` / error de red (`GEMINI_UNAVAILABLE` → HTTP `503`): máximo 1 reintento acotado solo ante `503`.
  - Timeout (`GEMINI_TIMEOUT` → HTTP `503`).
  - Respuesta JSON inválida o categoría/prioridad inexistente (`GEMINI_INVALID_RESPONSE` / `CATALOGO_INVALIDO` → HTTP `502`).
- Cada intento (exitoso o fallido) queda registrado en `ejecuciones_ia`. Ante cualquier fallo de Gemini, el registro ciudadano de reportes y la clasificación manual (**RF-023**) continúan operando normalmente.
- **Control humano obligatorio (RR-01, RR-02, RNF-016):**
  - Generar o rechazar una recomendación no modifica `reportes` ni dispara la detección de duplicados.
  - Solo al **aceptar** o **modificar** desde **UIW-07** (integrada en **UIW-06** y en `?vista=ia`) se ejecuta en una única transacción atómica: bloqueo por ciudadano (`DuplicadosRepository.lock_report_owner`), registro de decisión y evento `ia_aceptada`/`ia_modificada`, actualización de clasificación (`ReportesRepository.classify`) y reevaluación de duplicados (`DuplicadosRepository.reconcile_report`).
- **Limitaciones:**
  - La propuesta depende de la disponibilidad y cuota del nivel gratuito de Gemini y de la calidad de la descripción o fotografía suministrada.
  - No realiza identificación fotográfica automatizada de duplicados.
