import { apiUrl } from './api.ts';

export type AttestedDeviceBridge = {
  hasHardwareKey(): boolean;
  deleteHardwareKey(): boolean;
  generateAttestedKey(challenge: string): string[];
  signPop(message: string): string;
};

export type DeviceIdStore = {
  read(): Promise<string | null>;
  save(deviceId: string): Promise<void>;
  clear(): Promise<void>;
};

let customBridge: AttestedDeviceBridge | null | undefined;
let customStore: DeviceIdStore | null | undefined;

export function configureAttestationForTests(
  bridge: AttestedDeviceBridge | null,
  store: DeviceIdStore | null,
): void {
  customBridge = bridge;
  customStore = store;
}

function randomNonce(): string {
  const c = globalThis.crypto as { randomUUID?: () => string; getRandomValues?: (a: Uint8Array) => Uint8Array } | undefined;
  if (c?.randomUUID) return c.randomUUID();
  const bytes = new Uint8Array(16);
  if (c?.getRandomValues) c.getRandomValues(bytes);
  else for (let i = 0; i < 16; i += 1) bytes[i] = Math.floor(Math.random() * 256);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

async function resolveBridge(): Promise<AttestedDeviceBridge | null> {
  if (customBridge !== undefined) return customBridge;
  if (typeof navigator === 'undefined' || navigator.product !== 'ReactNative') return null;
  try {
    const mod = await import('../../modules/sgip-key-attestation/index.ts');
    return mod.getSgipKeyAttestationModule();
  } catch {
    return null;
  }
}

async function resolveStore(): Promise<DeviceIdStore | null> {
  if (customStore !== undefined) return customStore;
  if (typeof navigator === 'undefined' || navigator.product !== 'ReactNative') return null;
  try {
    const SecureStore = await import('expo-secure-store');
    const key = 'sgip.attested_device_id';
    const opts = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };
    return {
      read: () => SecureStore.getItemAsync(key, opts),
      save: (id: string) => SecureStore.setItemAsync(key, id, opts),
      clear: () => SecureStore.deleteItemAsync(key, opts),
    };
  } catch {
    return null;
  }
}

export async function clearAttestedDevice(): Promise<void> {
  const [bridge, store] = await Promise.all([resolveBridge(), resolveStore()]);
  try { await store?.clear(); } catch { /* ignore */ }
  try { bridge?.deleteHardwareKey(); } catch { /* ignore */ }
}

export async function buildMobileAttestationHeaders(
  method: string,
  pathWithQuery: string,
): Promise<Record<string, string>> {
  const [bridge, store] = await Promise.all([resolveBridge(), resolveStore()]);
  if (!bridge || !store) return {};

  let deviceId = await store.read();
  if (!deviceId || !bridge.hasHardwareKey()) {
    const chRes = await fetch(apiUrl('/api/v1/sesiones/movil/desafio', 'inicio de sesión'), {
      method: 'POST',
      headers: { 'X-SGIP-Canal': 'movil' },
      credentials: 'omit',
    });
    if (!chRes.ok) {
      throw new Error('No pudimos iniciar la verificación de seguridad del dispositivo.');
    }
    const { desafio } = (await chRes.json()) as { desafio: string };
    const chain = bridge.generateAttestedKey(desafio);

    const regRes = await fetch(apiUrl('/api/v1/sesiones/movil/registrar-dispositivo', 'inicio de sesión'), {
      method: 'POST',
      headers: { 'X-SGIP-Canal': 'movil', 'Content-Type': 'application/json' },
      credentials: 'omit',
      body: JSON.stringify({ desafio, cadena_certificados_b64: chain }),
    });
    if (!regRes.ok) {
      bridge.deleteHardwareKey();
      throw new Error('Este dispositivo o compilación no superó la verificación de integridad.');
    }
    const regData = (await regRes.json()) as { dispositivo_id: string };
    deviceId = regData.dispositivo_id;
    await store.save(deviceId);
  }

  const ts = Math.floor(Date.now() / 1000).toString();
  const nonce = randomNonce();
  const msg = `movil:${ts}:${nonce}:${method.toUpperCase()}:${pathWithQuery}`;
  const sig = bridge.signPop(msg);
  return {
    'X-SGIP-Dispositivo-Id': deviceId,
    'X-SGIP-Movil-Ts': ts,
    'X-SGIP-Movil-Nonce': nonce,
    'X-SGIP-Movil-Firma': sig,
  };
}
