import { apiUrl } from './api.ts';

export type Registration = { nombre: string; correo: string; contrasena: string };

export async function registerCitizen(payload: Registration): Promise<void> {
  const url = apiUrl('/api/v1/ciudadanos', 'registro');
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload), signal: controller.signal,
    });
    if (response.status === 201) return;
    if (response.status === 409) throw new Error('El correo ya está registrado. Usa otro correo.');
    if (response.status === 422) throw new Error('Revisa el nombre, correo y contraseña e intenta de nuevo.');
    throw new Error('El servicio no está disponible. Intenta más tarde.');
  } catch (error) {
    if (controller.signal.aborted) throw new Error('La solicitud tardó demasiado. El registro podría haberse completado; si reintentas y el correo ya existe, tu cuenta puede estar creada.');
    if (error instanceof TypeError) throw new Error('No pudimos conectar con el servicio. Comprueba tu conexión e intenta de nuevo.');
    throw error;
  } finally { clearTimeout(timeout); }
}
