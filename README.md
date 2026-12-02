# SGIP

## Sistema de Gestión de Incidencias en Pereira

Sistema de reporte y mantenimiento urbano que permite centralizar la
recepción, clasificación, asignación y seguimiento de incidencias
reportadas por la ciudadanía.

## Arquitectura

El sistema está compuesto por tres componentes principales:

- Web: React + TypeScript + Vite
- Mobile: React Native + Expo (Android mediante APK propio firmado; iOS excluido del alcance v1.0.0)
- Backend: Python + FastAPI
- Base de datos: PostgreSQL / Supabase

La aplicación Web y la aplicación Mobile se comunican exclusivamente
con el Backend mediante la API.

La [guía del entorno local para Windows](docs/entorno-local-windows.md) cubre la instalación, el arranque y las pruebas de los tres componentes.

## Estructura

```text
SGIP/
├── backend/
├── web/
├── mobile/
├── docs/
└── .github/
```

## Contexto y coordinación

- [Guía de coordinación de agentes](docs/orquestacion-agentes.md).
- [Modelo de datos: fuentes y contexto vigente](docs/contexto-modelo-datos.md), revisado 09/11/2026.
- [Comparación con la implementación y plan de alineación por etapas](docs/alineacion-modelo-datos.md).
- [Contrato RF-001 ratificado](docs/contrato-rf-001.md).

El modelo lógico de 32 entidades y 65 relaciones es una referencia documental; su actualización no significa que las migraciones o funcionalidades estén implementadas. El estado observado del código y las decisiones pendientes se detallan en los documentos anteriores.

## Entorno local

Ejecuta la API y sus pruebas con [Python y PostgreSQL nativo](backend/README.md).
Después conecta [web](web/README.md) y [móvil](mobile/RF001.md) a la URL de la API.

## Documentación definitiva (`v1.0.0`)

- [Manual técnico de instalación y ejecución](docs/manual-tecnico.md) y [despliegue en producción](docs/despliegue-produccion.md).
- [Manuales de usuario (Ciudadano, Funcionario, Administrador y Cuadrilla)](docs/manuales-usuario.md).
- [Arquitectura del sistema y diagramas](docs/arquitectura.md).
- [Modelo de base de datos y diccionario de datos (`001`–`013`)](docs/modelo-datos-diccionario.md).
- [Documentación de la API Central (`/api/v1`)](docs/api-sgip.md).
- [Integración real de Gemini API](docs/integracion-gemini.md).
- [Seguridad y canal operativo D15 / Android Key Attestation](docs/d15-canal-operativo.md).
- [Matriz de trazabilidad integral](docs/matriz-trazabilidad-sgip.md), [evidencias y limitaciones conocidas](docs/evidencias-y-limitaciones.md).
- [Guion de demostración y sustentación](docs/guion-demostracion.md), [protocolo de aceptación en producción](docs/protocolo-aceptacion-produccion.md) y [notas de lanzamiento `v1.0.0`](docs/notas-lanzamiento-v1.0.0.md).

## Desarrollo coordinado

Consulta la [guía de orquestación](docs/orquestacion-agentes.md) para trabajar
con los requisitos de Notion, delegar tareas y verificar entregas antes de publicarlas.
