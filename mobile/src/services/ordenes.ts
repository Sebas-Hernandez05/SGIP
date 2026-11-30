import { apiUrl } from './api.ts';
import { authHeaders, type MobileReportAuth } from './reportes.ts';

export type EvidenceMoment = 'antes' | 'durante' | 'despues';

export type MobileOrderPause = {
  id: string;
  actividad_id: string;
  pausa_en: string;
  reanudacion_en: string | null;
  motivo: string;
  pausada_por_nombre: string;
  reanudada_por_nombre: string | null;
};

export type MobileOrderEvidence = {
  id: string;
  actividad_id: string;
  momento: EvidenceMoment;
  nombre_archivo: string;
  mime_type: string;
  tamano_bytes: number;
  creado_en: string;
};

export type MobileOrderActivity = {
  id: string;
  orden_id: string;
  estado_codigo: string;
  titulo: string;
  descripcion: string;
  inicio_en: string | null;
  cierre_en: string | null;
  observacion: string | null;
  creada_en: string;
  pausas: MobileOrderPause[];
  evidencias: MobileOrderEvidence[];
};

export type MobileOrderHistory = {
  id: string;
  usuario_nombre: string;
  operacion: string;
  estado_anterior: string | null;
  estado_nuevo: string | null;
  observacion: string | null;
  fecha: string;
};

export type MobileOrderSummary = {
  id: string;
  codigo: string;
  reporte_id: string;
  reporte_codigo: string;
  reporte_ubicacion: string;
  prioridad_nombre: string;
  prioridad_nivel: number;
  area_responsable_nombre: string | null;
  cuadrilla_nombre: string | null;
  estado_codigo: string;
  fecha_objetivo: string;
  recursos_requeridos: string;
  creada_en: string;
};

export type MobileOrderDetail = MobileOrderSummary & {
  aceptada_en: string | null;
  aceptada_por_nombre: string | null;
  reporte_descripcion: string;
  reporte_categoria_nombre: string | null;
  reporte_zona_nombre: string | null;
  actividades: MobileOrderActivity[];
  historial: MobileOrderHistory[];
};

export class MobileOrderError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function squadEvidenceImageUrl(orderId: string, evidenceId: string): string {
  return apiUrl(`/api/v1/ordenes/${orderId}/evidencias/${evidenceId}`, 'ordenes');
}

async function uploadWithXhr(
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

async function fetchOrderJson<T>(path: string, auth: MobileReportAuth, init: RequestInit = {}): Promise<T> {
  const controller = new AbortController();
  const isMultipart = typeof FormData !== 'undefined' && init.body instanceof FormData;
  const timer = setTimeout(() => controller.abort(), isMultipart ? 45000 : 15000);
  try {
    const headers: Record<string, string> = { ...authHeaders(auth) };
    if (init.body && typeof init.body === 'string') headers['Content-Type'] = 'application/json';
    const targetUrl = apiUrl(`/api/v1/ordenes${path}`, 'ordenes');

    let status: number;
    let parsed: unknown = null;
    if (isMultipart && typeof XMLHttpRequest !== 'undefined') {
      const res = await uploadWithXhr(targetUrl, headers, init.body as FormData, auth.canal === 'web');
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
      if (res.ok) {
        parsed = await res.json();
      } else if (status === 409 || status === 422) {
        parsed = await res.json().catch(() => null);
      }
    }

    if (status < 200 || status >= 300) {
      if (status === 401) throw new MobileOrderError(401, 'Tu sesión expiró. Ingresa nuevamente.');
      if (status === 403) throw new MobileOrderError(403, 'No tienes permiso para operar esta orden.');
      if (status === 409 || status === 422) {
        const body = parsed as { detail?: unknown } | null;
        const msg = typeof body?.detail === 'string' && body.detail
          ? body.detail
          : 'Operación no permitida en el estado actual.';
        throw new MobileOrderError(status, msg);
      }
      throw new MobileOrderError(status, 'El servicio de órdenes no está disponible.');
    }
    return parsed as T;
  } catch (err) {
    if (err instanceof MobileOrderError) throw err;
    throw new MobileOrderError(0, 'No pudimos conectar con el servidor. Revisa tu conexión.');
  } finally {
    clearTimeout(timer);
  }
}

export function listMySquadOrders(auth: MobileReportAuth) {
  return fetchOrderJson<{ items: MobileOrderSummary[] }>('/mias', auth);
}

export function getMySquadOrderDetail(auth: MobileReportAuth, ordenId: string) {
  return fetchOrderJson<MobileOrderDetail>(`/mias/${ordenId}`, auth);
}

export function acceptMySquadOrder(auth: MobileReportAuth, ordenId: string) {
  return fetchOrderJson<MobileOrderDetail>(`/mias/${ordenId}/aceptar`, auth, { method: 'POST' });
}

export function startSquadActivity(auth: MobileReportAuth, ordenId: string, actividadId: string) {
  return fetchOrderJson<MobileOrderDetail>(`/mias/${ordenId}/actividades/${actividadId}/iniciar`, auth, { method: 'POST' });
}

export function pauseSquadActivity(auth: MobileReportAuth, ordenId: string, actividadId: string, motivo: string) {
  return fetchOrderJson<MobileOrderDetail>(`/mias/${ordenId}/actividades/${actividadId}/pausar`, auth, {
    method: 'POST',
    body: JSON.stringify({ motivo }),
  });
}

export function resumeSquadActivity(auth: MobileReportAuth, ordenId: string, actividadId: string) {
  return fetchOrderJson<MobileOrderDetail>(`/mias/${ordenId}/actividades/${actividadId}/reanudar`, auth, { method: 'POST' });
}

export function finishSquadActivity(auth: MobileReportAuth, ordenId: string, actividadId: string, observacion: string | null) {
  return fetchOrderJson<MobileOrderDetail>(`/mias/${ordenId}/actividades/${actividadId}/finalizar`, auth, {
    method: 'POST',
    body: JSON.stringify({ observacion }),
  });
}

export function uploadSquadActivityEvidence(
  auth: MobileReportAuth,
  ordenId: string,
  actividadId: string,
  form: FormData,
) {
  return fetchOrderJson<MobileOrderEvidence>(`/mias/${ordenId}/actividades/${actividadId}/evidencias`, auth, {
    method: 'POST',
    body: form,
  });
}
