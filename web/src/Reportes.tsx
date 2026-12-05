import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  ReportRequestError, addReportComment, classifyReport, createReport,
  getReportDetail, isReportProtected, listAllReports, listMyReports, listReportCatalogs,
} from './reportesApi'
import type { ReportCatalogs, ReportDetail, ReportSummary } from './reportesApi'
import EvidencePreview from './EvidencePreview'
import ReportAIPanel from './ReportAIPanel'
import ReportFollowupPanel from './ReportFollowupPanel'
import ReportReopeningPanel from './ReportReopeningPanel'
import './Accounts.css'
import './Parametrizacion.css'
import './Reportes.css'

type Mode = 'ciudadano' | 'funcionario'
type PageState =
  | { kind: 'loading' }
  | { kind: 'ready'; items: ReportSummary[]; catalogs?: ReportCatalogs }
  | { kind: 'blocked'; status: 401 | 403 }
  | { kind: 'error' }

const dateFmt = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Bogota' })

const operationLabels: Record<string, string> = {
  duplicidad_confirmada: 'Duplicidad confirmada',
  duplicidad_descartada: 'Coincidencia descartada',
  ia_aceptada: 'Recomendación IA aceptada',
  ia_modificada: 'Recomendación IA modificada',
  ia_rechazada: 'Recomendación IA rechazada',
  orden_creada: 'Orden de trabajo creada',
  orden_asignada: 'Orden asignada a cuadrilla',
  reapertura_solicitada: 'Reapertura solicitada',
  reapertura_aprobada: 'Reapertura aprobada',
  reapertura_rechazada: 'Reapertura rechazada',
  informacion_solicitada: 'Información solicitada',
  informacion_respondida: 'Información de seguimiento respondida',
  resolucion_confirmada: 'Resolución confirmada',
  reporte_cerrado: 'Cierre confirmado',
  validacion_ciudadana: 'Validación ciudadana registrada',
}
const reportIdPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i

export default function Reportes({ mode }: { mode: Mode }) {
  const [page, setPage] = useState<PageState>({ kind: 'loading' })
  const [onlyPending, setOnlyPending] = useState(false)
  const [creating, setCreating] = useState(false)
  const [detail, setDetail] = useState<ReportDetail | null>(null)
  const [detailQuery, setDetailQuery] = useState(() => {
    const id = new URLSearchParams(window.location.search).get('reporte_id')
    return id && reportIdPattern.test(id) ? { id } : null
  })
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [coords, setCoords] = useState<{ lat: string; lng: string }>({ lat: '', lng: '' })
  const [previewUrl, setPreviewUrl] = useState('')
  const heading = useRef<HTMLHeadingElement>(null)
  const detailHeading = useRef<HTMLHeadingElement>(null)

  function openDetail(reportId: string) {
    setDetail(null)
    setError('')
    setDetailQuery({ id: reportId })
  }

  useEffect(() => {
    if (!detailQuery) return
    const controller = new AbortController()
    getReportDetail(detailQuery.id, controller.signal).then(nextDetail => {
      if (!controller.signal.aborted) setDetail(nextDetail)
    }).catch(() => {
      if (!controller.signal.aborted) setError('No pudimos cargar el detalle del reporte.')
    }).finally(() => {
      if (!controller.signal.aborted) setDetailQuery(current => current === detailQuery ? null : current)
    })
    return () => controller.abort()
  }, [detailQuery])

  const detailId = detail?.id
  useEffect(() => {
    if (detailId && page.kind === 'ready') detailHeading.current?.focus()
  }, [detailId, page.kind])

  async function fetchList(currentMode: Mode, pendingFilter: boolean): Promise<PageState> {
    try {
      if (currentMode === 'ciudadano') {
        const res = await listMyReports()
        return { kind: 'ready', items: res.items }
      }
      const [res, catalogs] = await Promise.all([listAllReports(pendingFilter), listReportCatalogs()])
      return { kind: 'ready', items: res.items, catalogs }
    } catch (err) {
      if (err instanceof ReportRequestError && (err.status === 401 || err.status === 403)) {
        return { kind: 'blocked', status: err.status }
      }
      return { kind: 'error' }
    }
  }

  useEffect(() => {
    let active = true
    const run = async () => {
      try {
        if (mode === 'ciudadano') {
          const res = await listMyReports()
          if (active) setPage({ kind: 'ready', items: res.items })
          return
        }
        const [res, catalogs] = await Promise.all([listAllReports(onlyPending), listReportCatalogs()])
        if (active) setPage({ kind: 'ready', items: res.items, catalogs })
      } catch (err) {
        if (!active) return
        if (err instanceof ReportRequestError && (err.status === 401 || err.status === 403)) {
          setPage({ kind: 'blocked', status: err.status })
        } else {
          setPage({ kind: 'error' })
        }
      }
    }
    void run()
    return () => { active = false }
  }, [mode, onlyPending])

  async function reload(selectedId?: string) {
    setPage({ kind: 'loading' })
    const [next, updated] = await Promise.all([
      fetchList(mode, onlyPending),
      selectedId ? getReportDetail(selectedId).catch(() => null) : null,
    ])
    if (selectedId) setDetail(updated)
    setPage(next)
  }

  function detectLocation() {
    if (!navigator.geolocation) {
      setError('Tu navegador no admite geolocalización.')
      return
    }
    navigator.geolocation.getCurrentPosition(
      pos => {
        setCoords({ lat: pos.coords.latitude.toFixed(6), lng: pos.coords.longitude.toFixed(6) })
      },
      () => setError('No pudimos obtener tu ubicación automática. Escribe la dirección aproximada.'),
      { timeout: 8000 },
    )
  }

  async function submitReport(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    const fd = new FormData(e.currentTarget)
    const file = fd.get('foto')
    if (file instanceof File && file.size === 0) fd.delete('foto')
    if (!coords.lat || !coords.lng) {
      fd.delete('latitud')
      fd.delete('longitud')
    }
    try {
      const created = await createReport(fd)
      setCreating(false)
      setPreviewUrl('')
      setCoords({ lat: '', lng: '' })
      setNotice(`Reporte ${created.codigo} registrado con clasificación pendiente.`)
      await reload(created.id)
    } catch (err) {
      if (err instanceof ReportRequestError) {
        setError(err.status === 422
          ? 'Revisa la ubicación, la descripción (o fotografía válida) e intenta de nuevo.'
          : err.status === 401 || err.status === 403
            ? 'Tu sesión no está autorizada para registrar reportes.'
            : 'No pudimos guardar el reporte. Intenta más tarde.')
      } else {
        setError('Error de conexión al enviar el reporte.')
      }
    } finally {
      setBusy(false)
    }
  }

  async function submitComment(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!detail || busy) return
    setBusy(true)
    setError('')
    const form = e.currentTarget
    const fd = new FormData(form)
    const content = String(fd.get('contenido') ?? '').trim()
    try {
      await addReportComment(detail.id, content)
      form.reset()
      setNotice('Comentario registrado en el historial.')
      setDetail(await getReportDetail(detail.id))
    } catch {
      setError('No pudimos guardar el comentario.')
    } finally {
      setBusy(false)
    }
  }

  async function submitClassification(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!detail || busy) return
    setBusy(true)
    setError('')
    const fd = new FormData(e.currentTarget)
    try {
      const updated = await classifyReport(detail.id, {
        categoria_id: String(fd.get('categoria_id') ?? ''),
        prioridad_id: String(fd.get('prioridad_id') ?? '') || null,
        zona_id: String(fd.get('zona_id') ?? '') || null,
        estado_codigo: String(fd.get('estado_codigo') ?? '') || null,
        nota: String(fd.get('nota') ?? '').trim() || null,
      })
      setDetail(updated)
      setNotice(`Reporte ${updated.codigo} clasificado manualmente.`)
      await reload(updated.id)
    } catch (err) {
      setError(err instanceof ReportRequestError && err.status === 422
        ? 'Selecciona una categoría válida y verifica las opciones activas.'
        : 'No pudimos guardar la clasificación.')
    } finally {
      setBusy(false)
    }
  }

  const readyItems = page.kind === 'ready' ? page.items : []
  const pendingCount = readyItems.filter(r => r.clasificacion_pendiente).length
  const protectedState = detail ? isReportProtected(detail.estado_codigo) : false

  return (
    <div className="accounts-shell">
      <a className="skip-link" href="#contenido">Ir al contenido</a>
      <aside className="accounts-sidebar">
        <a className="brand" href="/" aria-label="SGIP, inicio"><span className="logo" aria-hidden="true">↗</span> SGIP</a>
        <nav aria-label="Reportes">
          {mode === 'ciudadano' ? (
            <a className="accounts-current" href="?vista=reportes" aria-current="page">Mis reportes</a>
          ) : (
            <>
              <a className="accounts-current" href="?vista=gestion-reportes" aria-current="page">Gestión de reportes</a>
              <a className="accounts-profile" href="?vista=ia">Clasificación IA</a>
              <a className="accounts-profile" href="?vista=duplicados">Posibles duplicados</a>
              <a className="accounts-profile" href="?vista=ordenes">Órdenes de trabajo</a>
              <a className="accounts-profile" href="?vista=indicadores">Indicadores</a>
            </>
          )}
          <a className="accounts-profile" href="?vista=notificaciones">Notificaciones</a>
        </nav>
        <a className="accounts-profile" href="?vista=ingresar">Mi sesión</a>
      </aside>
      <main id="contenido" className="accounts-content">
        <p className="eyebrow">{mode === 'ciudadano' ? 'Portal ciudadano · RF-020–027' : 'Gestión manual · RF-023, RF-053'}</p>
        <div className="accounts-heading">
          <h1 ref={heading} tabIndex={-1}>{mode === 'ciudadano' ? 'Mis reportes urbanos' : 'Bandeja de reportes'}</h1>
          {mode === 'ciudadano' && page.kind === 'ready' && (
            <button className="submit-button" type="button" onClick={() => {
              setDetailQuery(null)
              setCreating(true)
              setDetail(null)
              setError('')
            }}>
              Nuevo reporte
            </button>
          )}
        </div>

        <p className="accounts-notice" role="status">{notice}</p>
        {error && <p className="accounts-error" role="alert">{error}</p>}

        {page.kind === 'loading' && <section className="accounts-card"><p className="accounts-message">Cargando reportes…</p></section>}
        {page.kind === 'blocked' && (
          <section className="accounts-card">
            <div className="accounts-message">
              <p role="alert">{page.status === 401
                ? 'Tu sesión ya no está disponible. Ingresa de nuevo para continuar.'
                : 'Tu cuenta no tiene permiso para esta vista desde este canal.'}</p>
              <a href="?vista=ingresar">{page.status === 401 ? 'Iniciar sesión' : 'Volver a mi sesión'}</a>
            </div>
          </section>
        )}
        {page.kind === 'error' && (
          <section className="accounts-card">
            <div className="accounts-message">
              <p role="alert">No pudimos cargar los reportes.</p>
              <button type="button" className="secondary-button" onClick={() => void reload()}>Volver a cargar</button>
            </div>
          </section>
        )}

        {page.kind === 'ready' && (
          <>
            <div className="rep-stats">
              <div className="rep-stat highlight"><small>Total</small><strong>{readyItems.length}</strong></div>
              <div className="rep-stat"><small>Clasificación pendiente</small><strong>{pendingCount}</strong></div>
              <div className="rep-stat"><small>Clasificados</small><strong>{readyItems.length - pendingCount}</strong></div>
            </div>

            {creating && mode === 'ciudadano' && (
              <section className="accounts-card" aria-label="Registrar reporte" style={{ marginBottom: 20 }}>
                <h2>Registrar nuevo reporte</h2>
                <form onSubmit={submitReport} noValidate>
                  <div className="field">
                    <label htmlFor="r-ubi">Ubicación aproximada *</label>
                    <input id="r-ubi" name="ubicacion_texto" required minLength={3} placeholder="Ej. Av. 30 de Agosto # 42-10, Pereira" />
                  </div>
                  <div className="accounts-actions" style={{ justifyContent: 'flex-start', marginBottom: 14 }}>
                    <button type="button" className="secondary-button" onClick={detectLocation}>Usar ubicación del navegador</button>
                    {coords.lat && <small>Coordenadas: {coords.lat}, {coords.lng}</small>}
                  </div>
                  <input type="hidden" name="latitud" value={coords.lat} />
                  <input type="hidden" name="longitud" value={coords.lng} />
                  <div className="field">
                    <label htmlFor="r-desc">Descripción del problema (opcional si adjuntas fotografía)</label>
                    <textarea id="r-desc" name="descripcion" rows={3} placeholder="Describe qué ocurre y puntos de referencia..." />
                  </div>
                  <div className="field">
                    <label htmlFor="r-foto">Fotografía opcional (JPG, PNG o WEBP)</label>
                    <input id="r-foto" name="foto" type="file" accept="image/jpeg,image/png,image/webp" onChange={e => {
                      const f = e.target.files?.[0]
                      setPreviewUrl(f ? URL.createObjectURL(f) : '')
                    }} />
                    {previewUrl && <img className="rep-evidence-img" src={previewUrl} alt="Vista previa de fotografía" />}
                  </div>
                  <div className="accounts-actions">
                    <button type="button" className="secondary-button" disabled={busy} onClick={() => setCreating(false)}>Cancelar</button>
                    <button type="submit" className="submit-button" disabled={busy}>{busy ? 'Enviando…' : 'Enviar reporte'}</button>
                  </div>
                </form>
              </section>
            )}

            {mode === 'funcionario' && (
              <div style={{ marginBottom: 14 }}>
                <label className="param-check-row">
                  <input type="checkbox" checked={onlyPending} onChange={e => { setPage({ kind: 'loading' }); setOnlyPending(e.target.checked) }} />
                  Mostrar solo reportes pendientes de clasificación
                </label>
              </div>
            )}

            <section className="accounts-card" style={{ marginBottom: 20 }}>
              {readyItems.length === 0 ? (
                <p className="accounts-message">No hay reportes para mostrar.</p>
              ) : (
                <div className="accounts-table-wrap">
                  <table className="accounts-table">
                    <thead>
                      <tr>
                        <th>Código</th>
                        <th>Ubicación</th>
                        <th>Clasificación</th>
                        <th>Estado</th>
                        <th>Acción</th>
                      </tr>
                    </thead>
                    <tbody>
                      {readyItems.map(r => (
                        <tr key={r.id}>
                          <td><strong>{r.codigo}</strong><small>{dateFmt.format(new Date(r.creado_en))}</small></td>
                          <td>{r.ubicacion_texto}</td>
                          <td>{r.clasificacion_pendiente ? 'Pendiente' : `${r.categoria_nombre ?? '—'}${r.prioridad_nombre ? ` · ${r.prioridad_nombre}` : ''}`}</td>
                          <td><span className={`accounts-pill ${r.clasificacion_pendiente ? 'inactive' : 'active'}`}>{r.estado_codigo}</span></td>
                          <td>
                            <button type="button" className="secondary-button" onClick={() => openDetail(r.id)}>Ver detalle</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {detailQuery && <p role="status">Cargando detalle del reporte…</p>}
            {detail && (
              <section className="accounts-card" aria-label={`Detalle ${detail.codigo}`}>
                <div className="accounts-heading" style={{ marginBottom: 12 }}>
                  <div>
                    <p className="eyebrow">{detail.codigo} · {detail.estado_codigo}</p>
                    <h2 ref={detailHeading} tabIndex={-1}>{detail.ubicacion_texto}</h2>
                  </div>
                  <button type="button" className="secondary-button" onClick={() => setDetail(null)}>Cerrar detalle</button>
                </div>
                <div className="rep-detail-grid">
                  <div>
                    <p>{detail.descripcion || <em>Reporte registrado únicamente con fotografía.</em>}</p>
                    <p><strong>Categoría:</strong> {detail.categoria_nombre ?? 'Clasificación pendiente'} · <strong>Prioridad:</strong> {detail.prioridad_nombre ?? 'Pendiente'} · <strong>Zona:</strong> {detail.zona_nombre ?? 'Pendiente'}</p>
                    {detail.evidencias.map(ev => (
                      <EvidencePreview key={ev.id} reportId={detail.id} evidenceId={ev.id} nombre={ev.nombre_archivo} />
                    ))}
                    {!detail.evidencias.length && <p>No hay evidencias adjuntas.</p>}

                    <ReportFollowupPanel key={`seguimiento-${detail.id}`} reportId={detail.id} mode={mode} onChanged={async message => {
                      setNotice(message)
                      await reload(detail.id)
                    }} />

                    <h3 style={{ marginTop: 20 }}>Comentarios ({detail.comentarios.length})</h3>
                    {!detail.comentarios.length && <p>No hay comentarios registrados.</p>}
                    {detail.comentarios.map(c => (
                      <div key={c.id} style={{ padding: '8px 0', borderBottom: '1px solid #e6ece4' }}>
                        <strong>{c.autor_nombre}</strong> <small>({c.autor_rol} · {dateFmt.format(new Date(c.creado_en))})</small>
                        <p style={{ margin: '4px 0 0' }}>{c.contenido}</p>
                      </div>
                    ))}
                    <form onSubmit={submitComment} style={{ marginTop: 12 }}>
                      <div className="field">
                        <label htmlFor="c-txt">Agregar comentario</label>
                        <input id="c-txt" name="contenido" required placeholder="Escribe un comentario o aclaración..." />
                      </div>
                      <button type="submit" className="secondary-button" disabled={busy}>Publicar comentario</button>
                    </form>
                    <ReportReopeningPanel key={detail.id} reportId={detail.id} onChanged={async message => {
                      setNotice(message)
                      await reload(detail.id)
                    }} />
                  </div>

                  <div>
                    {mode === 'funcionario' && page.catalogs && (
                      <div style={{ marginBottom: 16, padding: 12, border: '1px solid #dce4dc', borderRadius: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                        <div>
                          <strong>Órdenes de trabajo (UIW-09)</strong>
                          <p style={{ margin: '2px 0 0', fontSize: 13 }}>
                            {protectedState ? 'El estado de atención de este reporte impide crear nuevas órdenes.'
                              : detail.prioridad_id
                              ? `Prioridad lista para orden: ${detail.prioridad_nombre}`
                              : 'Asigna una prioridad al reporte antes de crear una orden.'}
                          </p>
                        </div>
                        {detail.prioridad_id && !protectedState && (
                          <a className="submit-button" style={{ textDecoration: 'none' }} href={`?vista=ordenes&reporte_id=${detail.id}`}>
                            Crear orden de trabajo
                          </a>
                        )}
                      </div>
                    )}
                    {mode === 'funcionario' && page.catalogs && !protectedState && (
                      <ReportAIPanel
                        reportId={detail.id}
                        currentZonaId={detail.zona_id}
                        catalogs={page.catalogs}
                        onClassified={() => reload(detail.id)}
                      />
                    )}
                    {mode === 'funcionario' && page.catalogs && !protectedState && (
                      <div style={{ marginBottom: 20, padding: 14, border: '1px solid #dce4dc', borderRadius: 12 }}>
                        <h3>Clasificación manual (RF-023)</h3>
                        <form onSubmit={submitClassification}>
                          <div className="field">
                            <label htmlFor="f-cat">Categoría *</label>
                            <select id="f-cat" name="categoria_id" required defaultValue={detail.categoria_id ?? ''}>
                              <option value="">Selecciona categoría</option>
                              {page.catalogs.categorias.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
                            </select>
                          </div>
                          <div className="field">
                            <label htmlFor="f-prio">Prioridad</label>
                            <select id="f-prio" name="prioridad_id" defaultValue={detail.prioridad_id ?? ''}>
                              <option value="">Sin asignar</option>
                              {page.catalogs.prioridades.map(p => <option key={p.id} value={p.id}>{p.nombre} (Nivel {p.nivel})</option>)}
                            </select>
                          </div>
                          <div className="field">
                            <label htmlFor="f-zona">Zona</label>
                            <select id="f-zona" name="zona_id" defaultValue={detail.zona_id ?? ''}>
                              <option value="">Sin asignar</option>
                              {page.catalogs.zonas.map(z => <option key={z.id} value={z.id}>{z.nombre}</option>)}
                            </select>
                          </div>
                          <div className="field">
                            <label htmlFor="f-est">Estado</label>
                            <select id="f-est" name="estado_codigo" defaultValue={detail.estado_codigo}>
                              <option value="recibido">recibido</option>
                              <option value="clasificado">clasificado</option>
                              {page.catalogs.estados.filter(state => !isReportProtected(state.codigo) && !['recibido', 'clasificado'].includes(state.codigo))
                                .map(s => <option key={s.id} value={s.codigo}>{s.nombre}</option>)}
                            </select>
                          </div>
                          <div className="field">
                            <label htmlFor="f-nota">Nota de clasificación</label>
                            <input id="f-nota" name="nota" placeholder="Observación opcional" />
                          </div>
                          <button type="submit" className="submit-button" disabled={busy}>Guardar clasificación</button>
                        </form>
                      </div>
                    )}

                    <h3>Historial ({detail.historial.length})</h3>
                    {!detail.historial.length && <p>No hay acciones registradas.</p>}
                    <div className="rep-timeline">
                      {detail.historial.map(h => (
                        <div key={h.id} className="rep-timeline-item">
                          <strong>{operationLabels[h.operacion] ?? h.operacion.toUpperCase()}{h.estado_nuevo ? ` → ${h.estado_nuevo}` : ''}</strong>
                          {h.estado_anterior && h.estado_nuevo && h.estado_nuevo !== h.estado_anterior && <div><small>Estado anterior {h.estado_anterior}</small></div>}
                          <small>{h.actor_nombre} ({h.actor_rol}) · {dateFmt.format(new Date(h.fecha))}</small>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </section>
            )}
          </>
        )}
      </main>
    </div>
  )
}
