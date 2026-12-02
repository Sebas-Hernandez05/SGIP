# Manual Técnico de Instalación y Ejecución · SGIP

## 1. Requisitos del entorno
- **Backend:** Python `3.13.17`, PostgreSQL `16.16`, dependencias fijadas en `backend/requirements.txt` (`fastapi 0.165.0`, `psycopg`, `cryptography==51.0.0`, `httpx`, `uvicorn`, `pytest 9.2.0`).
- **Web + BFF:** Node.js `24.21.0`, React + Vite + TypeScript + `oxlint` (`web/package.json`).
- **Móvil Android:** Expo SDK `58`, React Native, Temurin JDK `17`, Android SDK (`platforms;android-36`/`37`, `build-tools;36.0.0`, `ndk;27.1.12297006`), Gradle (`mobile/android` generado vía `npx expo prebuild --platform android`).
- **Alcance de plataformas (`v1.0.0`):** Aplicación Web y Aplicación Móvil **Android** mediante APK propio firmado (`com.sgip.pereira.movil`).

## 2. Instalación y ejecución local (Windows)
El detalle completo de arranque aislado y puerto local se encuentra en [entorno-local-windows.md](entorno-local-windows.md). Resumen operativo:

1. **Base de datos y migraciones (`001`–`013`):**
   ```powershell
   $env:DATABASE_URL = "postgresql://<usuario>:<clave>@127.0.0.1:55432/sgip_dev"
   backend\.venv\Scripts\python.exe scripts\migrar_bd.py
   ```
   - `scripts/migrar_bd.py` usa `pg_advisory_lock(74839201)`, registra cada migración en `esquema_migraciones` y ejecuta `ROLLBACK` ante cualquier error.
2. **Backend FastAPI:**
   ```powershell
   cd backend
   ..\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Web (Vite / BFF mismo-origen):**
   ```powershell
   cd web
   npm ci
   npm run build
   # Desarrollo: npm run dev | Producción mismo-origen: BACKEND_API_URL=http://127.0.0.1:8000 node server.mjs
   ```
4. **Móvil Android (pruebas USB vs APK release independiente):**
   - **Pruebas unitarias y estáticas:** `npx expo lint`, `npx tsc --noEmit`, `node --test tests\*.test.mjs`.
   - **APK `release` independiente (sin Metro ni Expo Go):** configurar `EXPO_PUBLIC_API_URL=https://<url-desplegada>`, compilar `gradlew.bat assembleRelease`, firmar con `apksigner` usando el keystore privado fuera de Git (`sgip-release.jks`) y verificar firma con `apksigner verify --print-certs`.

## 3. Variables de entorno requeridas en producción
Consultar la matriz completa de despliegue, TLS `verify-full` (`PGSSLROOTCERT`), BFF HMAC y cron `evaluar_vencimientos` en [despliegue-produccion.md](despliegue-produccion.md).
