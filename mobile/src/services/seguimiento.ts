import { fetchMobileReportJson, type MobileReportAuth } from './reportes';

export type Notificacion = {
  id: string;
  tipo: string;
  mensaje: string;
  reporte_id: string | null;
  orden_id: string | null;
  creada_en: string;
  leida_en: string | null;
};

export type SolicitudReapertura = {
  id: string;
  estado: 'PENDIENTE' | 'APROBADA' | 'RECHAZADA';
  motivo: string;
  solicitada_en: string;
  motivo_decision: string | null;
  decidida_en: string | null;
};

export function listNotificaciones(auth: MobileReportAuth, offset: number, onlyUnread: boolean) {
  const search = new URLSearchParams({ offset: String(offset), solo_no_leidas: String(onlyUnread) });
  return fetchMobileReportJson<{ items: Notificacion[]; total_no_leidas: number; hay_mas: boolean }>(
    `?${search}`, auth, {}, 'notificaciones',
  );
}

export function markNotificacionRead(auth: MobileReportAuth, id: string) {
  return fetchMobileReportJson<Notificacion>(`/${id}/leer`, auth, { method: 'POST' }, 'notificaciones');
}

export function listReaperturas(auth: MobileReportAuth, reportId: string) {
  return fetchMobileReportJson<{ items: SolicitudReapertura[]; puede_solicitar: boolean }>(
    `/${reportId}/reaperturas`, auth,
  );
}

export function requestReapertura(auth: MobileReportAuth, reportId: string, motivo: string) {
  return fetchMobileReportJson<SolicitudReapertura>(`/${reportId}/reaperturas`, auth, {
    method: 'POST',
    body: JSON.stringify({ motivo }),
  });
}

export type SolicitudInformacion = {
  id: string;
  texto: string;
  solicitada_en: string;
  respuesta: string | null;
  respondida_en: string | null;
};

export type ValidacionCiudadana = {
  id: string;
  satisfactoria: boolean;
  comentario: string | null;
  creada_en: string;
};

export type SeguimientoCiudadano = {
  solicitudes_informacion: SolicitudInformacion[];
  validacion: ValidacionCiudadana | null;
  puede_valorar: boolean;
};

export function getSeguimiento(auth: MobileReportAuth, reportId: string) {
  return fetchMobileReportJson<SeguimientoCiudadano>(`/${reportId}/seguimiento`, auth);
}

export function responderSolicitud(auth: MobileReportAuth, reportId: string, requestId: string, texto: string) {
  return fetchMobileReportJson<SolicitudInformacion>(
    `/${reportId}/seguimiento/solicitudes-informacion/${requestId}/respuesta`, auth,
    { method: 'POST', body: JSON.stringify({ texto }) },
  );
}

export function valorarReporte(auth: MobileReportAuth, reportId: string, satisfactoria: boolean, comentario: string) {
  return fetchMobileReportJson<ValidacionCiudadana>(`/${reportId}/seguimiento/validacion`, auth, {
    method: 'POST', body: JSON.stringify({ satisfactoria, comentario: comentario || null }),
  });
}
