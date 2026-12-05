export function apiUrl(path: string, service: 'registro' | 'inicio de sesión' | 'reportes' | 'ordenes' | 'notificaciones'): string {
  const configured = process.env.EXPO_PUBLIC_API_URL;
  const configurationError = `El servicio de ${service} no está configurado`;
  if (!configured) throw new Error(`${configurationError}. Intenta más tarde.`);
  let base: URL;
  try {
    base = new URL(configured);
  } catch {
    throw new Error(`${configurationError} correctamente.`);
  }

  const lanHost = process.env.EXPO_PUBLIC_DEV_API_HOST;
  const local =
    ['localhost', '127.0.0.1', '10.0.2.2', '[::1]'].includes(base.hostname) ||
    base.hostname === lanHost;
  if (base.username || base.password || base.search || base.hash ||
      (base.protocol !== 'https:' && !(__DEV__ && local && base.protocol === 'http:'))) {
    throw new Error('El servicio requiere una conexión HTTPS segura.');
  }
  return `${base.toString().replace(/\/$/, '')}${path}`;
}

/** Uploads a multipart FormData payload via XMLHttpRequest for native Android/iOS compatibility. */
export async function uploadMultipartWithXhr(
  url: string,
  headers: Record<string, string>,
  form: FormData,
  withCredentials: boolean,
): Promise<{ status: number; bodyText: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', url);
    xhr.timeout = 45000;
    xhr.withCredentials = withCredentials;
    for (const [k, v] of Object.entries(headers)) {
      xhr.setRequestHeader(k, v);
    }
    xhr.onload = () => resolve({ status: xhr.status, bodyText: xhr.responseText ?? '' });
    xhr.onerror = () => reject(new Error('xhr_network_error'));
    xhr.ontimeout = () => reject(new Error('xhr_timeout'));
    xhr.send(form);
  });
}
