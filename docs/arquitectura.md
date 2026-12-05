# Arquitectura del Sistema y Diagramas · SGIP

## 1. Visión arquitectónica
SGIP implementa un **Monolito Modular en Capas** (`controllers` → `services` → `repositories` → `core`) con **API Central única (`/api/v1/*`)**:
- Ningún cliente (Web o Android) se conecta directamente a PostgreSQL, Supabase Storage ni Gemini API.
- El acceso operativo está segmentado por canal (`D15`): Web mediante proxy BFF mismo-origen firmado con HMAC-SHA256 y cookie `__Host-sgip_session`; Android mediante APK propio firmado (`com.sgip.pereira.movil`) con **Android Keystore Key Attestation** y **Proof-of-Possession (PoP)** ECDSA P-256.

## 2. Diagrama de Componentes
```mermaid
flowchart LR
  WebUI["Web React + Vite (UIW)"] -->|Same-Origin HTTPS + Cookie| BFF["Node BFF (web/server.mjs)"]
  AndroidUI["App Android APK (UIM, Expo SDK 58)"] -->|HTTPS + Bearer + PoP ECDSA| BFF
  BFF -->|Loopback con HMAC web o PoP Android| API["FastAPI Monolito Modular (/api/v1)"]
  API --> PG["PostgreSQL (Supabase, TLS verify-full)"]
  API --> Storage["Supabase Storage (Bucket privado sgip-evidencias)"]
  API --> Gemini["Gemini API (gemini-3.5-flash-lite)"]
  Cron["GitHub Actions, evaluador preparado cada 5 min"] -->|evaluar_vencimientos.py| PG
```

## 3. Diagrama de Despliegue (Alcance `v1.0.0`: Web + Android)
```mermaid
flowchart TD
  subgraph Cliente_Web["Navegador Usuario (Funcionario / Admin / Ciudadano)"]
    SPA["SPA React/Vite"]
  end
  subgraph Cliente_Android["Dispositivo Android (Ciudadano / Cuadrilla)"]
    APK["APK Firmado com.sgip.pereira.movil + TEE Keystore"]
  end
  subgraph Render["Render Free Web Service (Mismo Origen HTTPS)"]
    Node["Node server.mjs (:PORT)"] --> Uvicorn["Uvicorn + FastAPI (127.0.0.1:8000)"]
  end
  subgraph Supabase["Supabase Free"]
    DB["PostgreSQL (:5432 Session mode)"]
    Bucket["Storage Privado (sgip-evidencias)"]
  end
  SPA -->|HTTPS| Node
  APK -->|HTTPS| Node
  Uvicorn -->|TLS verify-full| DB
  Uvicorn -->|HTTPS Service Key| Bucket
```

## 4. Diagrama de Clases / Capas Backend
```mermaid
classDiagram
  class Controllers {
    +citizens, sessions, accounts
    +parametrizacion, reportes, duplicados
    +ia, ordenes, seguimiento, reaperturas
    +notificaciones, indicadores
  }
  class Services {
    +SessionService
    +ReportesService
    +DuplicadosService
    +IAService
    +OrdenesService
    +SeguimientoService
  }
  class Repositories {
    +SessionsRepository
    +ReportesRepository
    +OrdenesRepository
    +IARepository
  }
  class Core {
    +database.connect()
    +security (scrypt)
    +android_attestation
    +gemini.GeminiClassifierClient
    +storage.SupabaseStorageClient
  }
  Controllers --> Services
  Services --> Repositories
  Repositories --> Core
```

## 5. Diagrama de Casos de Uso (Actores y Canales)
```mermaid
flowchart LR
  C["Ciudadano (Web / Android)"] --> UC1["CU-01/02 Registro y Login"]
  C --> UC2["CU-03/04 Reportar y Consultar"]
  C --> UC3["CU-15/17/18 Seguimiento, Valoración y Reapertura"]
  F["Funcionario (Solo Web)"] --> UC4["CU-06 Clasificación IA/Manual"]
  F --> UC5["CU-23 Revisar Duplicados"]
  F --> UC6["CU-09/10/19 Órdenes, Cierre e Indicadores"]
  A["Administrador (Solo Web)"] --> UC7["CU-07/08/20 Catálogos, Cuadrillas y Cuentas"]
  A --> UC8["Revocar Dispositivo Android"]
  Q["Cuadrilla (Solo Android)"] --> UC9["CU-11..14 Aceptar Orden, Actividades y Evidencias"]
```

## 6. Diagrama de Secuencia (Autenticación Android + Operación Protegida)
```mermaid
sequenceDiagram
  participant App as App Android (TEE Keystore)
  participant API as FastAPI (/api/v1)
  participant DB as PostgreSQL
  App->>API: POST /sesiones/movil/desafio
  API->>DB: INSERT desafios_atestacion_movil (60s)
  API-->>App: desafio (nonce)
  App->>App: Genera clave ECDSA P-256 en TEE con setAttestationChallenge(desafio)
  App->>API: POST /sesiones/movil/registrar-dispositivo (cadena X.509)
  API->>API: Verifica raíces Google + CRL + OID 1.3.6.1.4.1.11129.2.1.17
  API->>DB: INSERT dispositivos_moviles_atestados
  API-->>App: dispositivo_id
  App->>API: POST /sesiones (correo, contrasena + firma PoP ECDSA)
  API->>DB: Verifica nonce único + reemplaza sesión vinculada a dispositivo_id
  API-->>App: token opaco Bearer
```
