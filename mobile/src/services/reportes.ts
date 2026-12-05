import { apiUrl, uploadMultipartWithXhr } from './api.ts';
import { buildMobileAttestationHeaders, clearAttestedDevice } from './attestation.ts';

export type MobileReportSummary = {
  id: string;
  codigo: string;
  ubicacion_texto: string;
  descripcion: string;
  categoria_nombre: string | null;
  prioridad_nombre: string | null;
  zona_nombre: string | null;
  estado_codigo: string;
  clasificacion_pendiente: boolean;
  creado_en: string;
  total_evidencias: number;
};

export type MobileReportDetail = MobileReportSummary & {
  evidencias: { id: string; nombre_archivo: string; mime_type: string; tamano_bytes: number }[];
  comentarios: { id: string; autor_nombre: string; autor_rol: string; contenido: string; creado_en: string }[];
  historial: { id: string; actor_nombre: string; operacion: string; estado_nuevo: string | null; fecha: string }[];
};

export type MobileReportAuth = { canal: 'web' } | { canal: 'movil'; token: string };

export class MobileReportError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function authHeaders(auth: MobileReportAuth): Record<string, string> {
  if (auth.canal === 'web') return { 'X-SGIP-Canal': 'web' };
  return { 'X-SGIP-Canal': 'movil', Authorization: `Bearer ${auth.token}` };
}

export function evidenceImageUrl(reportId: string, evidenceId: string): string {
  return apiUrl(`/api/v1/reportes/${reportId}/evidencias/${evidenceId}`, 'reportes');
}

export async function fetchMobileReportJson<T>(
  path: string,
  auth: MobileReportAuth,
  init: RequestInit = {},
  service: 'reportes' | 'notificaciones' = 'reportes',
): Promise<T> {
  const controller = new AbortController();
  const isMultipart = typeof FormData !== 'undefined' && init.body instanceof FormData;
  const timer = setTimeout(() => controller.abort(), isMultipart ? 45000 : 15000);
  try {
    const apiPath = `/api/v1/${service}${path}`;
    const method = (init.method ?? 'GET').toUpperCase();
    const attestHeaders = auth.canal === 'movil' ? await buildMobileAttestationHeaders(method, apiPath) : {};
    const headers: Record<string, string> = { ...authHeaders(auth), ...attestHeaders };
    if (init.body && typeof init.body === 'string') headers['Content-Type'] = 'application/json';
    const targetUrl = apiUrl(apiPath, service);
    let status: number;
    let parsed: unknown = null;
    if (isMultipart && typeof XMLHttpRequest !== 'undefined') {
      const res = await uploadMultipartWithXhr(targetUrl, headers, init.body as FormData, auth.canal === 'web');
      status = res.status;
      if (res.bodyText) {
        try { parsed = JSON.parse(res.bodyText); } catch { parsed = null; }
      }
    } else {
      const res = await fetch(targetUrl, {
        ...init,
        credentials: auth.canal === 'web' ? 'include' : 'omit',
        headers,
        signal: controller.signal,
      });
      status = res.status;
      parsed = await res.json().catch(() => null);
    }
    if (status < 200 || status >= 300) {
      if (status === 401) throw new MobileReportError(401, 'Tu sesión expiró. Ingresa nuevamente.');
      if (status === 403) {
        if (auth.canal === 'movil') await clearAttestedDevice();
        throw new MobileReportError(403, 'No tienes permiso para realizar esta acción.');
      }
      if ([409, 422].includes(status)) {
        const body = parsed as { detail?: unknown } | null;
        const msg = typeof body?.detail === 'string' && body.detail
          ? body.detail
          : 'Revisa la ubicación, descripción o fotografía.';
        throw new MobileReportError(status, msg);
      }
      throw new MobileReportError(status, 'El servicio no está disponible en este momento.');
    }
    return parsed as T;
  } catch (err) {
    if (err instanceof MobileReportError) throw err;
    throw new MobileReportError(0, 'No pudimos conectar con el servidor. Revisa tu conexión.');
  } finally {
    clearTimeout(timer);
  }
}

export function listMyMobileReports(auth: MobileReportAuth) {
  return fetchMobileReportJson<{ items: MobileReportSummary[] }>('/mios', auth);
}

export function getMobileReportDetail(auth: MobileReportAuth, id: string) {
  return fetchMobileReportJson<MobileReportDetail>(`/${id}`, auth);
}

export function createMobileReport(auth: MobileReportAuth, form: FormData) {
  return fetchMobileReportJson<MobileReportDetail>('', auth, { method: 'POST', body: form });
}

export function addMobileReportComment(auth: MobileReportAuth, id: string, contenido: string) {
  return fetchMobileReportJson(`/${id}/comentarios`, auth, {
    method: 'POST',
    body: JSON.stringify({ contenido }),
  });
}
