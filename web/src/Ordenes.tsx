import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  OrderRequestError, activityEvidenceUrl, assignOrderSquad, createOrder,
  getCompatibleSquads, getOrderDetail, listOrderCatalogs, listOrders,
} from './ordenesApi'
import type {
  OrderCatalogs, OrderDetail, OrderSummary, SquadCompatibilityPage,
} from './ordenesApi'
import { isReportProtected, listAllReports } from './reportesApi'
import type { ReportSummary } from './reportesApi'
import './Accounts.css'

type PageState =
  | { kind: 'loading' }
  | { kind: 'ready'; items: OrderSummary[]; catalogs: OrderCatalogs; reports: ReportSummary[] }
  | { kind: 'blocked'; status: 401 | 403 }
  | { kind: 'error' }

const dateFmt = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Bogota' })

function FieldEvidenceThumb({ ordenId, evidenciaId, label }: { ordenId: string; evidenciaId: string; label: string }) {
  const [src, setSrc] = useState('')
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    let objectUrl = ''
    fetch(activityEvidenceUrl(ordenId, evidenciaId), {
      credentials: 'include',
      headers: { 'X-SGIP-Canal': 'web' },
    })
      .then(res => {
        if (!res.ok) throw new Error('forbidden')
        return res.blob()
      })
      .then(blob => {
        objectUrl = URL.createObjectURL(blob)
        if (active) setSrc(objectUrl)
      })
      .catch(() => {
        if (active) setFailed(true)
      })
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [ordenId, evidenciaId])

  if (failed) return <small>No se pudo cargar {label}.</small>
  if (!src) return <small>Cargando {label}…</small>
  return <img src={src} alt={label} style={{ maxWidth: 180, maxHeight: 140, borderRadius: 8, border: '1px solid #dce4dc' }} />
}

export default function Ordenes() {
  const initialReportId = new URLSearchParams(window.location.search).get('reporte_id') ?? ''
  const [page, setPage] = useState<PageState>({ kind: 'loading' })
  const [selectedReportId, setSelectedReportId] = useState(initialReportId)
  const [fechaObjetivo, setFechaObjetivo] = useState('')
  const [recursos, setRecursos] = useState('')
  const [areaId, setAreaId] = useState('')
  const [selectedCaps, setSelectedCaps] = useState<string[]>([])
  const [actTitulo, setActTitulo] = useState('')
  const [actDesc, setActDesc] = useState('')
  const [obsCreate, setObsCreate] = useState('')
  const [createError, setCreateError] = useState('')

  const [detail, setDetail] = useState<OrderDetail | null>(null)
  const [squadsPage, setSquadsPage] = useState<SquadCompatibilityPage | null>(null)
  const [assignAreaId, setAssignAreaId] = useState('')
  const [assignObs, setAssignObs] = useState('')

  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  async function loadAll(openOrderId?: string) {
    try {
      const [ordersRes, catalogs, reportsRes] = await Promise.all([
        listOrders(),
        listOrderCatalogs(),
        listAllReports(false),
      ])
      setPage({ kind: 'ready', items: ordersRes.items, catalogs, reports: reportsRes.items })
      if (openOrderId) {
        const nextDetail = await getOrderDetail(openOrderId)
        setDetail(nextDetail)
        const nextArea = nextDetail.area_responsable_id ?? ''
        setAssignAreaId(nextArea)
        setSquadsPage(await getCompatibleSquads(openOrderId, nextArea || undefined))
      }
    } catch (err) {
      if (err instanceof OrderRequestError && (err.status === 401 || err.status === 403)) {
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
        const [ordersRes, catalogs, reportsRes] = await Promise.all([
          listOrders(),
          listOrderCatalogs(),
          listAllReports(false),
        ])
        if (active) setPage({ kind: 'ready', items: ordersRes.items, catalogs, reports: reportsRes.items })
      } catch (err) {
        if (!active) return
        if (err instanceof OrderRequestError && (err.status === 401 || err.status === 403)) {
          setPage({ kind: 'blocked', status: err.status })
        } else {
          setPage({ kind: 'error' })
        }
      }
    }
    void run()
    return () => { active = false }
  }, [])

  function toggleCap(id: string) {
    setSelectedCaps(prev => (prev.includes(id) ? prev.filter(item => item !== id) : [...prev, id]))
  }

  async function submitCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy) return
    const missing: string[] = []
    if (!selectedReport) missing.push('reporte asociado')
    if (!fechaObjetivo) missing.push('fecha y hora objetivo')
    if (!recursos.trim()) missing.push('recursos requeridos')
    if (missing.length > 0) {
      const msg = `Falta completar: ${missing.join(', ')}.`
      setCreateError(msg)
      setError(msg)
      return
    }
    setBusy(true)
    setCreateError('')
    setError('')
    setNotice('')
    try {
      const isoDate = new Date(fechaObjetivo).toISOString()
      const actividades = actTitulo.trim()
        ? [{ titulo: actTitulo.trim(), descripcion: actDesc.trim() }]
        : []
      const created = await createOrder({
        reporte_id: selectedReportId,
        fecha_objetivo: isoDate,
        recursos_requeridos: recursos.trim(),
        area_responsable_id: areaId || null,
        capacidad_ids: selectedCaps,
        observacion: obsCreate.trim() || null,
        actividades,
      })
      setRecursos('')
      setActTitulo('')
      setActDesc('')
      setObsCreate('')
      setSelectedCaps([])
      setNotice(`Orden ${created.codigo} creada con prioridad ${created.prioridad_nombre}.`)
      await loadAll(created.id)
    } catch (err) {
      const msg = err instanceof OrderRequestError ? err.message : 'No pudimos crear la orden de trabajo.'
      setCreateError(msg)
      setError(msg)
    } finally {
      setBusy(false)
    }
  }

  async function openOrder(ordenId: string) {
    setError('')
    setNotice('')
    try {
      const nextDetail = await getOrderDetail(ordenId)
      setDetail(nextDetail)
      const nextArea = nextDetail.area_responsable_id ?? ''
      setAssignAreaId(nextArea)
      setSquadsPage(await getCompatibleSquads(ordenId, nextArea || undefined))
    } catch (err) {
      setError(err instanceof OrderRequestError ? err.message : 'No pudimos cargar el detalle de la orden.')
    }
  }

  async function refreshSquads(nextArea: string) {
    setAssignAreaId(nextArea)
    if (!detail) return
    try {
      setSquadsPage(await getCompatibleSquads(detail.id, nextArea || undefined))
    } catch (err) {
      setError(err instanceof OrderRequestError ? err.message : 'No pudimos evaluar las cuadrillas.')
    }
  }

  async function handleAssign(cuadrillaId: string) {
    if (!detail || busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const updated = await assignOrderSquad(detail.id, {
        cuadrilla_id: cuadrillaId,
        area_responsable_id: assignAreaId || null,
        observacion: assignObs.trim() || null,
      })
      setAssignObs('')
      setNotice(`Orden ${updated.codigo} asignada a ${updated.cuadrilla_nombre}.`)
      await loadAll(updated.id)
    } catch (err) {
      setError(err instanceof OrderRequestError ? err.message : 'No pudimos asignar la cuadrilla.')
    } finally {
      setBusy(false)
    }
  }

  const eligibleReports = page.kind === 'ready'
    ? page.reports.filter(r => r.prioridad_id !== null && !isReportProtected(r.estado_codigo))
    : []
  const selectedReport = eligibleReports.find(r => r.id === selectedReportId)

  return (
    <div className="accounts-shell">
      <a className="skip-link" href="#contenido">Ir al contenido</a>
      <aside className="accounts-sidebar">
        <a className="brand" href="/" aria-label="SGIP, inicio"><span className="logo" aria-hidden="true">↗</span> SGIP</a>
        <nav aria-label="Gestión">
          <a className="accounts-profile" href="?vista=gestion-reportes">Gestión de reportes</a>
          <a className="accounts-profile" href="?vista=ia">Clasificación IA</a>
          <a className="accounts-profile" href="?vista=duplicados">Posibles duplicados</a>
          <a className="accounts-current" href="?vista=ordenes" aria-current="page">Órdenes de trabajo</a>
          <a className="accounts-profile" href="?vista=indicadores">Indicadores</a>
        </nav>
        <a className="accounts-profile" href="?vista=ingresar">Mi sesión</a>
      </aside>
      <main id="contenido" className="accounts-content">
        <p className="eyebrow">UIW-09 · RF-037–041, RF-046, RR-06, RR-07</p>
        <div className="accounts-heading">
          <h1>Órdenes de trabajo y asignación</h1>
        </div>

        <p className="accounts-notice" role="status">{notice}</p>
        {error && <p className="accounts-error" role="alert">{error}</p>}

        {page.kind === 'loading' && <section className="accounts-card"><p className="accounts-message">Cargando órdenes de trabajo…</p></section>}
        {page.kind === 'blocked' && (
          <section className="accounts-card">
            <p className="accounts-message" role="alert">
              {page.status === 401 ? 'Tu sesión ya no está disponible.' : 'No tienes permiso para gestionar órdenes desde este canal.'}
            </p>
          </section>
        )}
        {page.kind === 'error' && (
          <section className="accounts-card">
            <p className="accounts-message" role="alert">No pudimos cargar el módulo de órdenes.</p>
          </section>
        )}

        {page.kind === 'ready' && (
          <>
            <section className="accounts-card" aria-label="Crear orden de trabajo" style={{ marginBottom: 20 }}>
              <h2>Crear nueva orden de trabajo</h2>
              <form onSubmit={submitCreate} noValidate>
                <div className="field">
                  <label htmlFor="ord-rep">Reporte asociado (con prioridad asignada) *</label>
                  <select id="ord-rep" value={selectedReport?.id ?? ''} onChange={e => setSelectedReportId(e.target.value)} required>
                    <option value="">Selecciona un reporte clasificado</option>
                    {eligibleReports.map(r => (
                      <option key={r.id} value={r.id}>
                        {r.codigo} · {r.ubicacion_texto} (Prioridad: {r.prioridad_nombre})
                      </option>
                    ))}
                  </select>
                </div>

                {selectedReportId && !selectedReport && <p>El reporte elegido no está habilitado para crear una orden.</p>}
                {selectedReport && (
                  <p style={{ margin: '0 0 12px', padding: 10, borderRadius: 8, background: '#f5f8f4', border: '1px solid #dce4dc' }}>
                    <strong>Prioridad derivada del reporte (RF-038):</strong> {selectedReport.prioridad_nombre ?? 'Sin prioridad'}
                    {' · '}
                    <strong>Categoría:</strong> {selectedReport.categoria_nombre ?? 'Sin categoría'}
                    {' · '}
                    <strong>Zona:</strong> {selectedReport.zona_nombre ?? 'Sin asignar'}
                  </p>
                )}

                <div className="field">
                  <label htmlFor="ord-fecha">Fecha y hora objetivo de atención *</label>
                  <input
                    id="ord-fecha"
                    type="datetime-local"
                    value={fechaObjetivo}
                    onChange={e => setFechaObjetivo(e.target.value)}
                    required
                  />
                </div>

                <div className="field">
                  <label htmlFor="ord-rec">Recursos requeridos *</label>
                  <textarea
                    id="ord-rec"
                    rows={3}
                    value={recursos}
                    onChange={e => setRecursos(e.target.value)}
                    placeholder="Ej. Escalera dieléctrica, luminaria LED 100W, cinta de seguridad..."
                    required
                  />
                </div>

                <div className="field">
                  <label htmlFor="ord-area">Área responsable requerida</label>
                  <select id="ord-area" value={areaId} onChange={e => setAreaId(e.target.value)}>
                    <option value="">Definir al asignar</option>
                    {page.catalogs.areas_responsables.map(a => (
                      <option key={a.id} value={a.id}>{a.nombre}</option>
                    ))}
                  </select>
                </div>

                {page.catalogs.capacidades.length > 0 && (
                  <fieldset style={{ border: '1px solid #dce4dc', borderRadius: 8, padding: 10, marginBottom: 14 }}>
                    <legend style={{ fontSize: 14, fontWeight: 600 }}>Capacidades requeridas</legend>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
                      {page.catalogs.capacidades.map(c => (
                        <label key={c.id} className="param-check-row">
                          <input
                            type="checkbox"
                            checked={selectedCaps.includes(c.id)}
                            onChange={() => toggleCap(c.id)}
                          />
                          {c.nombre}
                        </label>
                      ))}
                    </div>
                  </fieldset>
                )}

                <div className="field">
                  <label htmlFor="ord-act-tit">Actividad inicial (opcional)</label>
                  <input
                    id="ord-act-tit"
                    value={actTitulo}
                    onChange={e => setActTitulo(e.target.value)}
                    placeholder="Ej. Inspección y reemplazo de luminaria"
                  />
                </div>
                {actTitulo.trim() && (
                  <div className="field">
                    <label htmlFor="ord-act-desc">Detalle de la actividad</label>
                    <input id="ord-act-desc" value={actDesc} onChange={e => setActDesc(e.target.value)} />
                  </div>
                )}

                <div className="field">
                  <label htmlFor="ord-obs">Observación de creación (opcional)</label>
                  <input id="ord-obs" value={obsCreate} onChange={e => setObsCreate(e.target.value)} />
                </div>

                {createError && <p className="accounts-error" role="alert" style={{ marginBottom: 12 }}>{createError}</p>}

                <button type="submit" className="submit-button" disabled={busy}>
                  {busy ? 'Guardando…' : 'Crear orden de trabajo'}
                </button>
              </form>
            </section>

            <section className="accounts-card" style={{ marginBottom: 20 }}>
              <h2>Órdenes registradas ({page.items.length})</h2>
              {page.items.length === 0 ? (
                <p className="accounts-message">Aún no hay órdenes de trabajo creadas.</p>
              ) : (
                <div className="accounts-table-wrap">
                  <table className="accounts-table">
                    <thead>
                      <tr>
                        <th>Orden</th>
                        <th>Reporte</th>
                        <th>Prioridad</th>
                        <th>Cuadrilla</th>
                        <th>Estado</th>
                        <th>Acción</th>
                      </tr>
                    </thead>
                    <tbody>
                      {page.items.map(o => (
                        <tr key={o.id}>
                          <td><strong>{o.codigo}</strong><small>{dateFmt.format(new Date(o.fecha_objetivo))}</small></td>
                          <td>{o.reporte_codigo}<small>{o.reporte_ubicacion}</small></td>
                          <td>{o.prioridad_nombre}</td>
                          <td>{o.cuadrilla_nombre ?? 'Sin asignar'}</td>
                          <td><span className={`accounts-pill ${o.estado_codigo === 'creada' ? 'inactive' : 'active'}`}>{o.estado_codigo}</span></td>
                          <td>
                            <button type="button" className="secondary-button" onClick={() => void openOrder(o.id)}>
                              Gestionar / Asignar
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {detail && (
              <section className="accounts-card" aria-label={`Orden ${detail.codigo}`}>
                <div className="accounts-heading" style={{ marginBottom: 12 }}>
                  <div>
                    <p className="eyebrow">{detail.codigo} · {detail.estado_codigo} · Prioridad {detail.prioridad_nombre}</p>
                    <h2>Reporte {detail.reporte_codigo} — {detail.reporte_ubicacion}</h2>
                  </div>
                  <button type="button" className="secondary-button" onClick={() => { setDetail(null); setSquadsPage(null) }}>Cerrar</button>
                </div>

                <p><strong>Recursos requeridos:</strong> {detail.recursos_requeridos}</p>
                <p>
                  <strong>Fecha objetivo:</strong> {dateFmt.format(new Date(detail.fecha_objetivo))}
                  {' · '}
                  <strong>Área requerida:</strong> {detail.area_responsable_nombre ?? 'Sin definir'}
                  {' · '}
                  <strong>Cuadrilla asignada:</strong> {detail.cuadrilla_nombre ?? 'Sin asignar'}
                </p>

                {detail.aceptada_en && (
                  <p>
                    <strong>Aceptada por cuadrilla:</strong> {detail.aceptada_por_nombre ?? 'Miembro'} · {dateFmt.format(new Date(detail.aceptada_en))}
                  </p>
                )}

                {detail.actividades.length > 0 && (
                  <div style={{ marginBottom: 14 }}>
                    <h3>Actividades y avance en campo ({detail.actividades.length})</h3>
                    <div style={{ display: 'grid', gap: 10 }}>
                      {detail.actividades.map(a => (
                        <div key={a.id} style={{ padding: 10, borderRadius: 8, border: '1px solid #dce4dc', background: '#fafcfa' }}>
                          <div>
                            <strong>{a.titulo}</strong> · <span className={`accounts-pill ${a.estado_codigo === 'finalizada' ? 'active' : 'inactive'}`}>{a.estado_codigo}</span>
                          </div>
                          {a.descripcion && <p style={{ margin: '4px 0 0' }}>{a.descripcion}</p>}
                          {(a.inicio_en || a.cierre_en) && (
                            <small style={{ display: 'block', marginTop: 4 }}>
                              {a.inicio_en ? `Inicio: ${dateFmt.format(new Date(a.inicio_en))}` : ''}
                              {a.inicio_en && a.cierre_en ? ' · ' : ''}
                              {a.cierre_en ? `Cierre: ${dateFmt.format(new Date(a.cierre_en))}` : ''}
                            </small>
                          )}
                          {a.observacion && <p style={{ margin: '4px 0 0', fontSize: 13 }}><strong>Cierre:</strong> {a.observacion}</p>}
                          {a.pausas.length > 0 && (
                            <div style={{ marginTop: 6, fontSize: 13 }}>
                              <strong>Pausas ({a.pausas.length}):</strong>
                              <ul style={{ margin: '4px 0 0 18px' }}>
                                {a.pausas.map(p => (
                                  <li key={p.id}>
                                    {p.motivo} ({dateFmt.format(new Date(p.pausa_en))}
                                    {p.reanudacion_en ? ` → ${dateFmt.format(new Date(p.reanudacion_en))}` : ' · en pausa'})
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}
                          {a.evidencias.length > 0 && (
                            <div style={{ marginTop: 8 }}>
                              <strong style={{ fontSize: 13 }}>Evidencias de campo ({a.evidencias.length}):</strong>
                              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 6 }}>
                                {a.evidencias.map(ev => (
                                  <div key={ev.id} style={{ display: 'grid', gap: 4 }}>
                                    <small><strong>{ev.momento.toUpperCase()}</strong> · {ev.nombre_archivo}</small>
                                    <FieldEvidenceThumb ordenId={detail.id} evidenciaId={ev.id} label={`${ev.momento}: ${ev.nombre_archivo}`} />
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div style={{ padding: 14, border: '1px solid #dce4dc', borderRadius: 12, marginBottom: 16 }}>
                  <h3>Asignación de cuadrilla compatible (RF-041, RR-07)</h3>
                  <div className="field">
                    <label htmlFor="asg-area">Área responsable para validar compatibilidad</label>
                    <select id="asg-area" value={assignAreaId} onChange={e => void refreshSquads(e.target.value)}>
                      <option value="">Selecciona área responsable</option>
                      {page.catalogs.areas_responsables.map(a => (
                        <option key={a.id} value={a.id}>{a.nombre}</option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="asg-obs">Observación de asignación (opcional)</label>
                    <input id="asg-obs" value={assignObs} onChange={e => setAssignObs(e.target.value)} />
                  </div>

                  {squadsPage && (
                    <div style={{ display: 'grid', gap: 10 }}>
                      {squadsPage.items.length === 0 ? (
                        <p className="accounts-message">No hay cuadrillas registradas.</p>
                      ) : (
                        squadsPage.items.map(sq => (
                          <div
                            key={sq.id}
                            style={{
                              padding: 10,
                              borderRadius: 8,
                              border: `1px solid ${sq.compatible ? '#b8d3b3' : '#e6c8c3'}`,
                              background: sq.compatible ? '#f5fbf4' : '#fdf7f6',
                              display: 'flex',
                              justifyContent: 'space-between',
                              alignItems: 'center',
                              gap: 12,
                              flexWrap: 'wrap',
                            }}
                          >
                            <div>
                              <strong>{sq.nombre}</strong> <small>({sq.area_responsable_nombre} · Zona {sq.zona_nombre} · {sq.miembros_count} miembros)</small>
                              <div style={{ fontSize: 13, marginTop: 4 }}>
                                {sq.compatible
                                  ? 'Compatible con área y capacidades requeridas.'
                                  : `No disponible: ${sq.motivos_incompatibilidad.join(' ')}`}
                              </div>
                            </div>
                            <button
                              type="button"
                              className={sq.compatible ? 'submit-button' : 'secondary-button'}
                              disabled={busy || !sq.compatible}
                              onClick={() => void handleAssign(sq.id)}
                            >
                              Asignar cuadrilla
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  )}
                </div>

                <h3>Historial de la orden ({detail.historial.length})</h3>
                <div className="rep-timeline">
                  {detail.historial.map(h => (
                    <div key={h.id} className="rep-timeline-item">
                      <strong>{h.operacion.toUpperCase()}{h.estado_nuevo ? ` → ${h.estado_nuevo}` : ''}</strong>
                      <small>{h.usuario_nombre} · {dateFmt.format(new Date(h.fecha))}</small>
                      {h.observacion && <p style={{ margin: '4px 0 0' }}>{h.observacion}</p>}
                    </div>
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </main>
    </div>
  )
}
