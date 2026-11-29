# SGIP-ENTORNO-01

Entrega de la instrucción 01.1 sobre `develop` en `7ef296c71d18fc6fee5da31fedb1ba085c7635b6`. Rama `entrega/entorno-local`. Fecha 29/11/2026.

## Fuentes y alcance

- [Proyecto SGIP](https://app.notion.com/p/3de14e04c5cb8030af75c0a1fcb134e1) y [Seguridad y Base del Sistema](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5), con el seguimiento de RF-001 y dependencias del 29/11/2026.
- [Contrato RF-001](../docs/contrato-rf-001.md) y [guía de coordinación](../docs/orquestacion-agentes.md). Los clientes usan la API central. El clúster es local, escucha en loopback y usa la migración `001`.

## Entregables

| Tarea | Responsable | Entregable |
| --- | --- | --- |
| ENT-01 | Especialista de entorno | Scripts de preparación, arranque y QA en `scripts/entorno/`, con runtime externo y puertos configurables. |
| ENT-02 | Coordinación | [Guía reproducible](../docs/entorno-local-windows.md) y prueba de registro desde los dos clientes en navegador. |
| ENT-03 | Calidad y coordinación | [Evidencia de reproducción y pruebas](evidence/entorno-01.1.md) en una copia de trabajo limpia y una instancia independiente. |
| DEP-01 | Especialista de dependencias | [Impacto de los hallazgos y propuestas de corrección](../docs/compatibilidad-entorno-local.md). Los lockfiles conservan su contenido. |

## Criterios pendientes fuera del entorno local

- Android físico se verificará durante RF-002, con Expo Go compatible con SDK 57.
- Las comprobaciones autenticadas de Supabase Storage y Gemini corresponden a las etapas de esas integraciones.
- Las propuestas de dependencias se consideran para una entrega de correcciones con regresión y aprobación propias.

La validación del retiro de Docker se registra en una entrega independiente.
