# Manual Técnico de Instalación y Ejecución · SGIP

## 1. Requisitos del entorno
- **Backend:** Python `3.13.17`, PostgreSQL `16.16`, dependencias fijadas en `backend/requirements.txt` (`fastapi 0.165.0`, `psycopg`, `cryptography==51.0.0`, `httpx`, `uvicorn`, `pytest 9.2.0`).
- **Web + BFF:** Node.js `24.21.0`, React + Vite + TypeScript + `oxlint` (`web/package.json`).
- **Móvil Android:** Expo SDK `58`, React Native, Temurin JDK `17`, Android SDK (`platforms;android-36`/`37`, `build-tools;36.0.0`, `ndk;27.1.12297006`), Gradle (`mobile/android` generado vía `npx expo prebuild --platform android`).
- **Alcance de plataformas (`v1.0.0`):** Aplicación Web y Aplicación Móvil **Android** mediante APK propio firmado (`com.sgip.pereira.movil`).

## 2. Clonado limpio e instalación local (Windows verificado vs macOS de referencia)
- **Estado de verificación en `13.3.1`:** los pasos de clonado, migración `001`–`013`, backend FastAPI, pruebas `pytest`/`unittest`, BFF Node y compilación `web/dist` fueron **verificados directamente en Windows 11**. Las instrucciones equivalentes para **macOS** ([entorno-local-macos.md](entorno-local-macos.md)) permanecen **no probadas directamente en esta fase** (se mantienen de referencia de entregas previas).

1. **Clonar el repositorio y preparar Python:**
   ```bash
   git clone https://github.com/Sebas-Hernandez05/SGIP.git
   cd SGIP
   ```
   - **Windows (verificado):** consultar [entorno-local-windows.md](entorno-local-windows.md) para crear `backend\.venv` e instalar `pip install -r backend/requirements.txt`.
   - **macOS (referencia no probada en `13.3.1`):** consultar [entorno-local-macos.md](entorno-local-macos.md).
2. **Base de datos y migraciones (`001`–`013`, verificado en Windows):**
   ```powershell
   $env:DATABASE_URL = "postgresql://<usuario>:<clave>@127.0.0.1:55432/sgip_dev"
   backend\.venv\Scripts\python.exe scripts\migrar_bd.py
   ```
   - `scripts/migrar_bd.py` usa `pg_advisory_lock(74839201)`, registra cada migración en `esquema_migraciones` y ejecuta `ROLLBACK` ante cualquier error.
3. **Backend FastAPI (verificado en Windows):**
   ```powershell
   cd backend
   ..\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
4. **Web + BFF mismo-origen (verificado en Windows):**
   ```powershell
   cd web
   npm ci
   npm run build
   # Desarrollo: npm run dev | Producción mismo-origen (requiere web/dist compilado): BACKEND_API_URL=http://127.0.0.1:8000 node server.mjs
   ```
5. **Móvil Android (verificado en Windows):**
   - **Pruebas unitarias y estáticas:** `cd mobile && npm ci`, `npx expo lint`, `npx tsc --noEmit`, `node --test tests\*.test.mjs`.
   - **APK `release` independiente (sin Metro ni Expo Go):** configurar `EXPO_PUBLIC_API_URL=https://<url-desplegada>`, compilar `gradlew.bat assembleRelease`, firmar con `apksigner` usando el keystore privado fuera de Git (`sgip-release.jks`) y verificar firma con `apksigner verify --print-certs`.

## 3. Variables de entorno requeridas en producción
Consultar la matriz completa de despliegue, TLS `verify-full` (`PGSSLROOTCERT`), BFF HMAC y cron `evaluar_vencimientos` en [despliegue-produccion.md](despliegue-produccion.md).
