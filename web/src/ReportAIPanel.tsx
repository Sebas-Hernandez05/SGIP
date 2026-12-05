import { useEffect, useState } from 'react'
import {
  AIRequestError, decideAIRecommendation, getReportAIState, requestAIRecommendation,
} from './iaApi'
import type { AIRecommendation, ReportAIState } from './iaApi'
import type { ReportCatalogs } from './reportesApi'

type Props = {
  reportId: string
  currentZonaId: string | null
  catalogs: ReportCatalogs
  onClassified: () => Promise<void>
}

export default function ReportAIPanel({ reportId, currentZonaId, catalogs, onClassified }: Props) {
  const [aiState, setAiState] = useState<ReportAIState | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState(false)

  const [modCategoriaId, setModCategoriaId] = useState('')
  const [modPrioridadId, setModPrioridadId] = useState('')
  const [modZonaId, setModZonaId] = useState(currentZonaId ?? '')
  const [modResumen, setModResumen] = useState('')
  const [observacion, setObservacion] = useState('')

  async function loadState() {
    setLoading(true)
    setError('')
    try {
      const next = await getReportAIState(reportId)
      setAiState(next)
      syncDraft(next.recomendacion_actual, currentZonaId)
    } catch (err) {
      setError(err instanceof AIRequestError ? err.message : 'No pudimos consultar el estado de IA.')
    } finally {
      setLoading(false)
    }
  }

  function syncDraft(rec: AIRecommendation | null, zonaId: string | null) {
    setModCategoriaId(rec?.categoria_sugerida_id ?? '')
    setModPrioridadId(rec?.prioridad_sugerida_id ?? '')
    setModZonaId(zonaId ?? '')
    setModResumen(rec?.resumen_sugerido ?? '')
    setObservacion('')
    setEditing(false)
  }

  useEffect(() => {
    void loadState()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reportId])

  async function handleGenerate() {
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const createdRec = await requestAIRecommendation(reportId)
      setAiState(prev => ({
        reporte_id: reportId,
        ultima_ejecucion: prev?.ultima_ejecucion ?? null,
        recomendacion_actual: createdRec,
        historial_ejecuciones: prev?.historial_ejecuciones ?? [],
      }))
      syncDraft(createdRec, currentZonaId)
      setNotice('Recomendación generada por Gemini. Revisa la propuesta antes de confirmarla.')
    } catch (err) {
      try {
        const next = await getReportAIState(reportId)
        setAiState(next)
      } catch {
        // ignore refresh error
      }
      setError(err instanceof AIRequestError ? err.message : 'No pudimos obtener recomendación de IA.')
    } finally {
      setBusy(false)
    }
  }

  async function handleDecision(decision: 'ACEPTADA' | 'MODIFICADA' | 'RECHAZADA') {
    const rec = aiState?.recomendacion_actual
    if (!rec || busy) return
    if (decision === 'MODIFICADA' && !modCategoriaId) {
      setError('Selecciona una categoría válida para confirmar la modificación.')
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const body = decision === 'RECHAZADA'
        ? {
            decision,
            observacion_revision: observacion.trim() || null,
          }
        : decision === 'ACEPTADA'
          ? {
              decision,
              zona_id: modZonaId || null,
              observacion_revision: observacion.trim() || null,
            }
          : {
              decision,
              categoria_id: modCategoriaId,
              prioridad_id: modPrioridadId || null,
              zona_id: modZonaId || null,
              resumen_confirmado: modResumen.trim() || null,
              observacion_revision: observacion.trim() || null,
            }
      await decideAIRecommendation(rec.id, body)
      const next = await getReportAIState(reportId)
      setAiState(next)
      setEditing(false)
      if (decision === 'RECHAZADA') {
        setNotice('Recomendación rechazada. La clasificación del reporte no fue modificada.')
      } else {
        setNotice('Clasificación confirmada y guardada. Se actualizó la detección de duplicados.')
        await onClassified()
      }
    } catch (err) {
      if (err instanceof AIRequestError && err.status === 409) {
        await loadState()
      }
      setError(err instanceof AIRequestError ? err.message : 'No pudimos registrar tu decisión.')
    } finally {
      setBusy(false)
    }
  }

  const rec = aiState?.recomendacion_actual ?? null
  const exec = aiState?.ultima_ejecucion ?? null

  return (
    <div style={{ marginBottom: 20, padding: 14, border: '1px solid #c9d8c5', borderRadius: 12, background: '#f8fbf7' }}>
      <div className="accounts-heading" style={{ marginBottom: 8 }}>
        <div>
          <p className="eyebrow" style={{ marginBottom: 2 }}>Asistencia IA (UIW-07 · RF-030–036)</p>
          <h3 style={{ margin: 0 }}>Recomendación de Gemini</h3>
        </div>
        <button
          type="button"
          className="secondary-button"
          disabled={busy || loading}
          onClick={() => void handleGenerate()}
        >
          {busy ? 'Analizando…' : rec ? 'Nueva recomendación IA' : 'Solicitar recomendación IA'}
        </button>
      </div>

      <p style={{ margin: '0 0 10px', fontSize: 13, color: '#455445' }}>
        La IA solo propone categoría, prioridad, resumen y justificación. Ningún cambio se aplica sin tu confirmación (RR-01, RR-02).
      </p>

      {notice && <p className="accounts-notice" role="status">{notice}</p>}
      {error && <p className="accounts-error" role="alert">{error}</p>}

      {loading && <p className="accounts-message">Consultando historial de IA…</p>}

      {!loading && exec && exec.estado === 'FALLIDA' && (
        <div style={{ padding: 10, borderRadius: 8, background: '#fff4f2', border: '1px solid #ecc6c1', marginBottom: 10 }}>
          <strong>Último intento fallido ({exec.modelo})</strong>
          <p style={{ margin: '4px 0 0', fontSize: 13 }}>
            {exec.error_detalle ?? 'El proveedor no estuvo disponible.'} La clasificación manual sigue disponible.
          </p>
        </div>
      )}

      {!loading && !rec && (
        <p style={{ margin: 0, fontSize: 14 }}>Aún no hay recomendaciones generadas para este reporte.</p>
      )}

      {!loading && rec && (
        <div style={{ display: 'grid', gap: 8 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
            <span className={`accounts-pill ${rec.decision === 'PENDIENTE' ? 'inactive' : 'active'}`}>
              Decisión humana: {rec.decision}
            </span>
            {rec.confianza !== null && (
              <small>Confianza estimada: {Math.round(rec.confianza * 100)}%</small>
            )}
          </div>

          <div style={{ padding: 10, borderRadius: 8, background: '#ffffff', border: '1px solid #dce4dc' }}>
            <p style={{ margin: '0 0 6px' }}>
              <strong>Categoría propuesta:</strong> {rec.categoria_sugerida_nombre ?? 'Sin propuesta'}
              {' · '}
              <strong>Prioridad propuesta:</strong> {rec.prioridad_sugerida_nombre ?? 'Sin propuesta'}
            </p>
            {rec.resumen_sugerido && (
              <p style={{ margin: '0 0 6px' }}>
                <strong>Resumen sugerido:</strong> {rec.resumen_sugerido}
              </p>
            )}
            <p style={{ margin: 0 }}>
              <strong>Justificación básica:</strong> {rec.justificacion}
            </p>
          </div>

          {rec.decision === 'PENDIENTE' ? (
            <div style={{ display: 'grid', gap: 10, marginTop: 4 }}>
              <div className="field" style={{ marginBottom: 0 }}>
                <label htmlFor={`ia-zona-${reportId}`}>Zona para confirmar clasificación (opcional)</label>
                <select id={`ia-zona-${reportId}`} value={modZonaId} onChange={e => setModZonaId(e.target.value)}>
                  <option value="">Conservar / Sin asignar</option>
                  {catalogs.zonas.map(z => <option key={z.id} value={z.id}>{z.nombre}</option>)}
                </select>
              </div>

              {editing && (
                <div style={{ padding: 10, borderRadius: 8, background: '#ffffff', border: '1px solid #dce4dc', display: 'grid', gap: 8 }}>
                  <div className="field" style={{ marginBottom: 0 }}>
                    <label htmlFor={`ia-cat-${reportId}`}>Categoría definitiva *</label>
                    <select id={`ia-cat-${reportId}`} value={modCategoriaId} onChange={e => setModCategoriaId(e.target.value)}>
                      <option value="">Selecciona categoría</option>
                      {catalogs.categorias.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
                    </select>
                  </div>
                  <div className="field" style={{ marginBottom: 0 }}>
                    <label htmlFor={`ia-prio-${reportId}`}>Prioridad definitiva</label>
                    <select id={`ia-prio-${reportId}`} value={modPrioridadId} onChange={e => setModPrioridadId(e.target.value)}>
                      <option value="">Sin asignar</option>
                      {catalogs.prioridades.map(p => <option key={p.id} value={p.id}>{p.nombre} (Nivel {p.nivel})</option>)}
                    </select>
                  </div>
                  <div className="field" style={{ marginBottom: 0 }}>
                    <label htmlFor={`ia-res-${reportId}`}>Resumen confirmado (opcional)</label>
                    <input id={`ia-res-${reportId}`} value={modResumen} onChange={e => setModResumen(e.target.value)} />
                  </div>
                </div>
              )}

              <div className="field" style={{ marginBottom: 0 }}>
                <label htmlFor={`ia-obs-${reportId}`}>Observación de revisión (opcional)</label>
                <input
                  id={`ia-obs-${reportId}`}
                  value={observacion}
                  onChange={e => setObservacion(e.target.value)}
                  placeholder="Motivo de aceptación, ajuste o rechazo"
                />
              </div>

              <div className="accounts-actions" style={{ justifyContent: 'flex-start', flexWrap: 'wrap' }}>
                {!editing ? (
                  <>
                    <button
                      type="button"
                      className="submit-button"
                      disabled={busy}
                      onClick={() => void handleDecision('ACEPTADA')}
                    >
                      Aceptar y clasificar
                    </button>
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={busy}
                      onClick={() => setEditing(true)}
                    >
                      Modificar propuesta
                    </button>
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={busy}
                      onClick={() => void handleDecision('RECHAZADA')}
                    >
                      Rechazar recomendación
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      type="button"
                      className="submit-button"
                      disabled={busy}
                      onClick={() => void handleDecision('MODIFICADA')}
                    >
                      Confirmar modificación
                    </button>
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={busy}
                      onClick={() => setEditing(false)}
                    >
                      Cancelar ajuste
                    </button>
                  </>
                )}
              </div>
            </div>
          ) : (
            <div style={{ padding: 10, borderRadius: 8, background: '#eef4ed', fontSize: 13 }}>
              <strong>Resolución registrada: {rec.decision}</strong>
              {rec.revisado_por_nombre && <span> · Por {rec.revisado_por_nombre}</span>}
              {rec.categoria_confirmada_nombre && (
                <p style={{ margin: '4px 0 0' }}>
                  <strong>Confirmado:</strong> {rec.categoria_confirmada_nombre}
                  {rec.prioridad_confirmada_nombre ? ` · ${rec.prioridad_confirmada_nombre}` : ''}
                </p>
              )}
              {rec.observacion_revision && (
                <p style={{ margin: '4px 0 0' }}>
                  <strong>Observación:</strong> {rec.observacion_revision}
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
