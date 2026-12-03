import { apiUrl } from './api.ts';
import { buildMobileAttestationHeaders, clearAttestedDevice } from './attestation.ts';

export type Credentials = { correo: string; contrasena: string };

export type Session = {
  usuario: { id: string; nombre: string; correo: string; rol: string };
  expira_en: string;
  inactiva_en: string;
};

type TokenStore = {
  read(): Promise<string | null>;
  save(token: string): Promise<void>;
  clear(): Promise<void>;
};

type Mode = { canal: 'web' } | { canal: 'movil'; store: TokenStore };

const invalidResponse = 'La API devolvió una sesión que no se pudo verificar.';
const storageError = 'No pudimos usar el almacenamiento seguro. Intenta de nuevo.';

function validToken(value: unknown): value is string {
  return typeof value === 'string' && value.length > 0 && !/\s/.test(value);
}

function object(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

export function sessionDeadline(session: Session): number {
  return Math.min(Date.parse(session.expira_en), Date.parse(session.inactiva_en));
}

function parseSession(value: unknown): Session {
  if (object(value) && object(value.usuario)) {
    const { usuario, expira_en, inactiva_en } = value;
    const { id, nombre, correo, rol } = usuario;
    if (typeof id === 'string' && typeof nombre === 'string' && typeof correo === 'string' &&
        typeof rol === 'string' && typeof expira_en === 'string' && typeof inactiva_en === 'string') {
      const session = { usuario: { id, nombre, correo, rol }, expira_en, inactiva_en };
      if (sessionDeadline(session) > Date.now()) return session;
    }
  }
  throw new Error(invalidResponse);
}

function responseError(status: number): Error {
  if (status === 401) return new Error('El correo o la contraseña no son correctos.');
  if (status === 403) return new Error('Tu cuenta no tiene acceso desde esta aplicación.');
  if (status === 422) return new Error('Revisa el correo y la contraseña.');
  return new Error('El servicio no está disponible. Intenta más tarde.');
}

export function createSessionClient(mode: Mode) {
  const store = mode.canal === 'movil' ? mode.store : null;

  async function readToken(): Promise<string | null> {
    try {
      const token = await store?.read();
      return validToken(token) ? token : null;
    } catch {
      throw new Error(storageError);
    }
  }

  async function clearToken(): Promise<void> {
    try {
      await store?.clear();
    } catch {
      throw new Error(storageError);
    }
  }

  async function request(method: 'POST' | 'GET' | 'DELETE', token?: string, credentials?: Credentials) {
    const path = method === 'POST' ? '/api/v1/sesiones' : '/api/v1/sesiones/actual';
    const url = apiUrl(path, 'inicio de sesión');
    const attestHeaders = mode.canal === 'movil' ? await buildMobileAttestationHeaders(method, path) : {};
    const headers: Record<string, string> = { 'X-SGIP-Canal': mode.canal, ...attestHeaders };
    if (credentials) headers['Content-Type'] = 'application/json';
    if (token) headers.Authorization = `Bearer ${token}`;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);

    try {
      const response = await fetch(url, {
        method,
        headers,
        credentials: store ? 'omit' : 'include',
        body: credentials ? JSON.stringify(credentials) : undefined,
        redirect: 'error',
        signal: controller.signal,
      });
      if (response.status === 200 || response.status === 201) {
        const value: unknown = await response.json();
        return { status: response.status, value };
      }
      if (response.status === 403 && mode.canal === 'movil') {
        await clearAttestedDevice();
      }
      return { status: response.status, value: undefined };
    } catch (error) {
      if (controller.signal.aborted) throw new Error('La solicitud tardó demasiado. Intenta de nuevo.');
      if (error instanceof TypeError) {
        throw new Error('No pudimos conectar con el servicio. Comprueba tu conexión e intenta de nuevo.');
      }
      throw new Error(invalidResponse);
    } finally {
      clearTimeout(timeout);
    }
  }

  async function close(token?: string): Promise<void> {
    const { status } = await request('DELETE', token);
    if (status !== 204 && status !== 401) throw responseError(status);
  }

  return {
    async signIn(credentials: Credentials): Promise<Session> {
      const { status, value } = await request('POST', undefined, credentials);
      if (status !== 201) throw responseError(status);
      const token = object(value) ? value.token : undefined;
      const session = parseSession(value);
      if (store) {
        if (!validToken(token)) throw new Error(invalidResponse);
        try {
          await store.save(token);
        } catch {
          try { await close(token); } catch { /* La nueva sesión no se habilita localmente. */ }
          throw new Error(storageError);
        }
      } else if (token !== undefined) {
        throw new Error(invalidResponse);
      }
      return session;
    },

    async restore(): Promise<Session | null> {
      const token = await readToken();
      if (store && !token) return null;
      const { status, value } = await request('GET', token ?? undefined);
      if (status === 401) {
        await clearToken();
        return null;
      }
      if (status !== 200) throw responseError(status);
      return parseSession(value);
    },

    async signOut(): Promise<void> {
      const token = await readToken();
      if (!store || token) await close(token ?? undefined);
      await clearToken();
    },
  };
}
