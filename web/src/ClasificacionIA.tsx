import { useEffect, useState } from 'react'
import { AIRequestError, decideAIRecommendation, listAIRecommendations } from './iaApi'
import type { AIRecommendation } from './iaApi'
import { listReportCatalogs } from './reportesApi'
import type { ReportCatalogs } from './reportesApi'
import './Accounts.css'

type PageState =
  | { kind: 'loading' }
  | { kind: 'ready'; items: AIRecommendation[]; catalogs: ReportCatalogs }
  | { kind: 'blocked'; status: 401 | 403 }
  | { kind: 'error' }

export default function ClasificacionIA() {
  const [page, setPage] = useState<PageState>({ kind: 'loading' })
  const [filter, setFilter] = useState<string>('PENDIENTE')
  const [selected, setSelected] = useState<AIRecommendation | null>(null)
  const [catId, setCatId] = useState('')
  const [prioId, setPrioId] = useState('')
  const [zonaId, setZonaId] = useState('')
  const [obs, setObs] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  async function load(decisionFilter: string) {
    try {
      const [res, catalogs] = await Promise.all([
        listAIRecommendations(decisionFilter || undefined),
        listReportCatalogs(),
      ])
      setPage({ kind: 'ready', items: res.items, catalogs })
    } catch (err) {
      if (err instanceof AIRequestError && (err.status === 401 || err.status === 403)) {
        setPage({ kind: 'blocked', status: err.status })
      } else {
        setPage({ kind: 'error' })
      }
    }
  }

  useEffect(() => {
    let active = true
    const run = async () => {
      try {
        const [res, catalogs] = await Promise.all([
          listAIRecommendations(filter || undefined),
          listReportCatalogs(),
        ])
        if (active) setPage({ kind: 'ready', items: res.items, catalogs })
      } catch (err) {
        if (!active) return
        if (err instanceof AIRequestError && (err.status === 401 || err.status === 403)) {
          setPage({ kind: 'blocked', status: err.status })
        } else {
          setPage({ kind: 'error' })
        }
      }
    }
    void run()
    return () => { active = false }
  }, [filter])

  function openRec(rec: AIRecommendation) {
    setSelected(rec)
    setCatId(rec.categoria_sugerida_id ?? '')
    setPrioId(rec.prioridad_sugerida_id ?? '')
    setZonaId('')
    setObs('')
    setError('')
    setNotice('')
  }

  async function resolve(decision: 'ACEPTADA' | 'MODIFICADA' | 'RECHAZADA') {
    if (!selected || busy) return
    if (decision === 'MODIFICADA' && !catId) {
      setError('Selecciona una categoría válida para modificar la recomendación.')
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const updated = await decideAIRecommendation(selected.id, {
        decision,
        categoria_id: decision === 'MODIFICADA' ? catId : undefined,
        prioridad_id: decision === 'MODIFICADA' ? (prioId || null) : undefined,
        zona_id: decision !== 'RECHAZADA' ? (zonaId || null) : undefined,
        observacion_revision: obs.trim() || null,
      })
      setSelected(updated)
      setNotice(`Recomendación de ${updated.reporte_codigo} marcada como ${updated.decision}.`)
      await load(filter)
    } catch (err) {
      setError(err instanceof AIRequestError ? err.message : 'No pudimos registrar la decisión.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="accounts-shell">
      <a className="skip-link" href="#contenido">Ir al contenido</a>
      <aside className="accounts-sidebar">
        <a className="brand" href="/" aria-label="SGIP, inicio"><span className="logo" aria-hidden="true">↗</span> SGIP</a>
        <nav aria-label="Gestión">
          <a className="accounts-profile" href="?vista=gestion-reportes">Gestión de reportes</a>
          <a className="accounts-current" href="?vista=ia" aria-current="page">Clasificación IA</a>
          <a className="accounts-profile" href="?vista=duplicados">Posibles duplicados</a>
          <a className="accounts-profile" href="?vista=ordenes">Órdenes de trabajo</a>
          <a className="accounts-profile" href="?vista=indicadores">Indicadores</a>
        </nav>
        <a className="accounts-profile" href="?vista=ingresar">Mi sesión</a>
      </aside>
      <main id="contenido" className="accounts-content">
        <p className="eyebrow">UIW-07 · RF-030–036, RR-01, RR-02</p>
        <div className="accounts-heading">
          <h1>Revisión de recomendaciones de IA</h1>
        </div>

        <p className="accounts-notice" role="status">{notice}</p>
        {error && <p className="accounts-error" role="alert">{error}</p>}

        <div style={{ marginBottom: 14, display: 'flex', gap: 10, alignItems: 'center' }}>
          <label htmlFor="ia-filter">Estado de revisión:</label>
          <select id="ia-filter" value={filter} onChange={e => { setPage({ kind: 'loading' }); setFilter(e.target.value) }}>
            <option value="PENDIENTE">Pendientes</option>
            <option value="ACEPTADA">Aceptadas</option>
            <option value="MODIFICADA">Modificadas</option>
            <option value="RECHAZADA">Rechazadas</option>
            <option value="">Todas</option>
          </select>
        </div>

        {page.kind === 'loading' && <section className="accounts-card"><p className="accounts-message">Cargando recomendaciones…</p></section>}
        {page.kind === 'blocked' && (
          <section className="accounts-card">
            <p className="accounts-message" role="alert">
              {page.status === 401 ? 'Tu sesión ya no está disponible.' : 'No tienes permiso para acceder desde este canal.'}
            </p>
          </section>
        )}
        {page.kind === 'error' && (
          <section className="accounts-card">
            <p className="accounts-message" role="alert">No pudimos cargar las recomendaciones de IA.</p>
          </section>
        )}

        {page.kind === 'ready' && (
          <>
            <section className="accounts-card" style={{ marginBottom: 20 }}>
              {page.items.length === 0 ? (
                <p className="accounts-message">No hay recomendaciones en este estado.</p>
              ) : (
                <div className="accounts-table-wrap">
                  <table className="accounts-table">
                    <thead>
                      <tr>
                        <th>Reporte</th>
                        <th>Propuesta IA</th>
                        <th>Justificación</th>
                        <th>Decisión</th>
                        <th>Acción</th>
                      </tr>
                    </thead>
                    <tbody>
                      {page.items.map(r => (
                        <tr key={r.id}>
                          <td><strong>{r.reporte_codigo}</strong><small>{r.reporte_ubicacion}</small></td>
                          <td>{r.categoria_sugerida_nombre ?? '—'} · {r.prioridad_sugerida_nombre ?? '—'}</td>
                          <td>{r.justificacion}</td>
                          <td><span className={`accounts-pill ${r.decision === 'PENDIENTE' ? 'inactive' : 'active'}`}>{r.decision}</span></td>
                          <td>
                            <button type="button" className="secondary-button" onClick={() => openRec(r)}>
                              Revisar
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {selected && (
              <section className="accounts-card" aria-label={`Revisión ${selected.reporte_codigo}`}>
                <div className="accounts-heading" style={{ marginBottom: 12 }}>
                  <div>
                    <p className="eyebrow">{selected.reporte_codigo} · {selected.decision}</p>
                    <h2>{selected.reporte_ubicacion}</h2>
                  </div>
                  <button type="button" className="secondary-button" onClick={() => setSelected(null)}>Cerrar</button>
                </div>
                <p>{selected.reporte_descripcion || <em>Reporte únicamente fotográfico.</em>}</p>
                <p><strong>Categoría sugerida:</strong> {selected.categoria_sugerida_nombre ?? '—'} · <strong>Prioridad sugerida:</strong> {selected.prioridad_sugerida_nombre ?? '—'}</p>
                {selected.resumen_sugerido && <p><strong>Resumen IA:</strong> {selected.resumen_sugerido}</p>}
                <p><strong>Justificación:</strong> {selected.justificacion}</p>

                {selected.decision === 'PENDIENTE' && (
                  <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
                    <div className="field">
                      <label htmlFor="tray-cat">Categoría (para modificar)</label>
                      <select id="tray-cat" value={catId} onChange={e => setCatId(e.target.value)}>
                        <option value="">Selecciona categoría</option>
                        {page.catalogs.categorias.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
                      </select>
                    </div>
                    <div className="field">
                      <label htmlFor="tray-prio">Prioridad (para modificar)</label>
                      <select id="tray-prio" value={prioId} onChange={e => setPrioId(e.target.value)}>
                        <option value="">Sin asignar</option>
                        {page.catalogs.prioridades.map(p => <option key={p.id} value={p.id}>{p.nombre}</option>)}
                      </select>
                    </div>
                    <div className="field">
                      <label htmlFor="tray-zona">Zona (opcional)</label>
                      <select id="tray-zona" value={zonaId} onChange={e => setZonaId(e.target.value)}>
                        <option value="">Sin asignar</option>
                        {page.catalogs.zonas.map(z => <option key={z.id} value={z.id}>{z.nombre}</option>)}
                      </select>
                    </div>
                    <div className="field">
                      <label htmlFor="tray-obs">Observación de revisión</label>
                      <input id="tray-obs" value={obs} onChange={e => setObs(e.target.value)} placeholder="Motivo opcional" />
                    </div>
                    <div className="accounts-actions" style={{ justifyContent: 'flex-start' }}>
                      <button type="button" className="submit-button" disabled={busy} onClick={() => void resolve('ACEPTADA')}>Aceptar</button>
                      <button type="button" className="secondary-button" disabled={busy} onClick={() => void resolve('MODIFICADA')}>Modificar y confirmar</button>
                      <button type="button" className="secondary-button" disabled={busy} onClick={() => void resolve('RECHAZADA')}>Rechazar</button>
                    </div>
                  </div>
                )}
              </section>
            )}
          </>
        )}
      </main>
    </div>
  )
}
