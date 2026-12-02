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
