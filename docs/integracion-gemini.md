# Integración Real de Inteligencia Artificial (Gemini API) · SGIP

Implementado en [backend/app/core/gemini.py](../backend/app/core/gemini.py), [backend/app/services/ia.py](../backend/app/services/ia.py) y [backend/app/controllers/ia.py](../backend/app/controllers/ia.py) (`RF-030`–`RF-036`, `CU-06`, `RR-01`, `RR-02`, `RNF-015`, `RNF-016`).

## 1. Objetivo y principio de supervisión humana
Asistir al funcionario en la clasificación preliminar de reportes urbanos proponiendo categoría, prioridad, resumen y justificación. Todas las recomendaciones quedan en estado **`PENDIENTE`** hasta que un funcionario autorizado las apruebe o modifique (`RR-01`, `RR-02`); la IA nunca clasifica ni cierra casos de forma autónoma.

## 2. Modelo, endpoint y datos enviados (`RNF-015`)
- **Modelo por defecto:** `gemini-3.5-flash-lite` (configurable mediante `GEMINI_MODEL`).
- **Endpoint:** `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` con cabecera `x-goog-api-key` y `temperature: 0.2`.
- **Datos enviados:** código del reporte, descripción y ubicación textual recortadas, zona, indicador de foto sin descripción, número de evidencias, catálogos y hasta dos imágenes originales. La solicitud omite los campos estructurados de identidad y los tokens de los usuarios. El backend no redacta texto libre ni fotografías. Las pruebas académicas deben usar datos ficticios o previamente anonimizados.

## 3. Prompt estructurado (`sgip-ia-v1`) y esquema de respuesta
`build_prompt` establece el rol asistente, advierte explícitamente tratar el texto del reporte como datos no confiables (mitigación contra *prompt injection*) e incluye las definiciones de categorías y prioridades activas. Se fuerza `responseMimeType: "application/json"` con `responseSchema` estricto:
- `categoria_nombre` (`enum` exacto de categorías activas).
- `prioridad_nombre` (`enum` exacto de prioridades activas).
- `resumen` (`string | null`, máx. 500 caracteres al persistir).
- `justificacion` (`string`, máx. 1000 caracteres al persistir).
- `confianza` (`number` normalizado en `[0, 1]`).

## 4. Manejo de errores, reintentos y clasificación manual
- **Timeout:** configurable mediante `GEMINI_TIMEOUT_SECONDS` (acotado entre `3.0` y `60.0 s`, por defecto `20.0 s`).
- **Reintento acotado:** como máximo **1** reintento únicamente ante `503` transitorio; nunca reintenta `404` ni `429`.
- **Códigos controlados y alternativa segura:**
  - `GEMINI_UNCONFIGURED` / `GEMINI_TIMEOUT` / `GEMINI_UNAVAILABLE` / `GEMINI_MODEL_NOT_FOUND` → HTTP `503`.
  - `GEMINI_QUOTA_EXCEEDED` (`429`) → HTTP `429` indicando que la clasificación manual sigue disponible.
  - `GEMINI_INVALID_RESPONSE` / otros códigos HTTP → HTTP `502`.
  - Toda ejecución (exitosa o fallida) queda auditada en `ejecuciones_ia`. Ante cualquier fallo del proveedor externo, el funcionario puede clasificar directamente mediante `PATCH /api/v1/reportes/{report_id}/clasificacion`.
