# SGIP-SDK58 — Migración de cliente móvil a Expo SDK 58 estable

- **Rama**: `entrega/actualizacion-sdk58`
- **Base**: `develop` (`bc6807b`)
- **Fecha**: 2026-11-29
- **Documentación oficial**:
  - [Expo SDK 58 Changelog](https://expo.dev/changelog/sdk-58)
  - [Upgrading Expo SDK Walkthrough](https://docs.expo.dev/workflow/upgrading-expo-sdk-walkthrough/)

## Cambios realizados

1. **Dependencias (`mobile/package.json`, `mobile/package-lock.json`)**:
   - Actualizado `expo` (`^58.1.0`), `react` (`19.3.0`), `react-dom` (`19.3.0`), `react-native` (`0.88.1`), `expo-router` (`~58.0.33`), `expo-secure-store` (`~58.0.3`), `eslint-config-expo` (`~58.0.4`) y módulos Expo compatibles con SDK 58.
2. **Compatibilidad TypeScript con React Native 0.88 (`mobile/src/`)**:
   - Uso de `ComponentRef<typeof TextInput>` para refs de `TextInput` en `index.tsx` e `ingresar.tsx`.
   - Ajuste de `useColorScheme()` (`scheme === 'dark' ? 'dark' : 'light'`) en `use-theme.ts`, `app-tabs.tsx` y `app-tabs.web.tsx`.
   - Desestructuración de `ref` en `TabButton` (`app-tabs.web.tsx`).

## Comparación de vulnerabilidades (`npm audit`)

- **Antes (SDK 57)**: `6` (`0` críticas, `3` altas en `expo-router`/`query-string`/`decode-uri-component`, `3` moderadas en `minimatch`).
- **Después (SDK 58)**: **`3` moderadas** (`0` críticas, **`0` altas**). Todas las vulnerabilidades altas quedaron resueltas; solo permanecen 3 moderadas en `minimatch` bajo `@expo/fingerprint` (herramienta CLI local sin exposición en el dispositivo).

## Verificaciones

- `npx expo install --check`: `Dependencies are up to date`.
- `npx expo-doctor`: **20/20 checks passed**.
- `npm run lint` (`expo lint`) + `npx tsc --noEmit`: **0 errores**.
- `node --test tests/*.test.mjs`: **11/11 passed** (registro, sesiones y SecureStore).
- `npx expo export --platform android` (1622 módulos, `.hbc` 3.9 MB) y `--platform ios` (1517 módulos, `.hbc` 3.6 MB): **OK**.
