import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import {
  ParamRequestError, createParam, editParam, listAvailableMembers, listParam, toggleParamState,
} from './parametrizacionApi'
import type { AvailableMember, BaseCatalogItem, CuadrillaItem, ParamTab } from './parametrizacionApi'
import './Accounts.css'
import './Parametrizacion.css'

const TABS: { id: ParamTab; label: string; rf: string }[] = [
  { id: 'categorias', label: 'Categorías', rf: 'RF-006–009' },
  { id: 'prioridades', label: 'Prioridades', rf: 'RF-010' },
  { id: 'zonas', label: 'Zonas', rf: 'RF-011–013' },
  { id: 'estados', label: 'Estados', rf: 'RF-014' },
  { id: 'acuerdos', label: 'Acuerdos (SLA)', rf: 'SLA' },
  { id: 'tipos-evidencia', label: 'Tipos de evidencia', rf: 'RF-015' },
  { id: 'areas-responsables', label: 'Áreas responsables', rf: 'RF-019' },
  { id: 'capacidades', label: 'Capacidades', rf: 'RF-019' },
  { id: 'cuadrillas', label: 'Cuadrillas operativas', rf: 'RF-019 · CU-08' },
]

type AuxRefs = {
  categorias: BaseCatalogItem[]
  prioridades: BaseCatalogItem[]
  areas: BaseCatalogItem[]
  zonas: BaseCatalogItem[]
  capacidades: BaseCatalogItem[]
  miembros: AvailableMember[]
}

const emptyRefs: AuxRefs = { categorias: [], prioridades: [], areas: [], zonas: [], capacidades: [], miembros: [] }

type PageState =
  | { kind: 'loading' }
  | { kind: 'ready'; items: BaseCatalogItem[]; refs: AuxRefs }
  | { kind: 'blocked'; status: 401 | 403 }
  | { kind: 'error' }

type Action = { kind: 'create' } | { kind: 'edit' | 'toggle'; item: BaseCatalogItem }

function ParamDialog({ title, busy, children, onClose }: {
  title: string; busy: boolean; children: ReactNode; onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const prev = document.activeElement
    el.showModal()
    return () => {
      el.close()
      if (prev instanceof HTMLElement && prev.isConnected) prev.focus()
    }
  }, [])
  return (
    <dialog ref={ref} className="accounts-dialog" aria-labelledby="param-dialog-title" onCancel={e => {
      e.preventDefault()
      if (!busy) onClose()
    }}>
      <h2 id="param-dialog-title">{title}</h2>
      {children}
    </dialog>
  )
}

function errMsg(error: unknown): string {
  if (error instanceof ParamRequestError) {
    if (error.status === 409) return 'Ya existe un registro con ese nombre, código o nivel.'
    if (error.status === 422) return 'Revisa los valores ingresados e intenta de nuevo.'
    if (error.status === 404) return 'El registro o una referencia ya no está disponible.'
    if (error.status === 503) return 'El servicio no está disponible. Intenta más tarde.'
  }
  return 'No pudimos guardar el cambio. Revisa tu conexión e intenta de nuevo.'
}

function ParamEditor({ tab, action, refs, onClose, onSaved, onBlocked }: {
  tab: ParamTab; action: Action; refs: AuxRefs
  onClose: () => void; onSaved: (msg: string) => void; onBlocked: (status: 401 | 403) => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const item = action.kind === 'create' ? null : action.item
  const squad = tab === 'cuadrillas' && item ? (item as CuadrillaItem) : null
  const [capIds, setCapIds] = useState<string[]>(squad ? squad.capacidades.map(c => c.id) : [])
  const [memIds, setMemIds] = useState<string[]>(squad ? squad.miembros.map(m => m.usuario_id) : [])
  const [leaderId, setLeaderId] = useState<string>(squad?.miembros.find(m => m.es_lider)?.usuario_id ?? '')

  const title = action.kind === 'create'
    ? 'Nuevo registro'
    : action.kind === 'edit'
      ? 'Editar registro'
      : item?.activo ? 'Desactivar registro' : 'Activar registro'

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    try {
      if (action.kind === 'toggle' && item) {
        await toggleParamState(tab, item.id, !item.activo)
        onSaved(item.activo ? 'Registro desactivado.' : 'Registro activado.')
        return
      }
      const fd = new FormData(e.currentTarget)
      let payload: Record<string, unknown> = {}
      if (tab === 'categorias' || tab === 'areas-responsables') {
        payload = { nombre: String(fd.get('nombre') ?? ''), descripcion: String(fd.get('descripcion') ?? '') }
      } else if (tab === 'prioridades') {
        payload = { nombre: String(fd.get('nombre') ?? ''), nivel: Number(fd.get('nivel')), descripcion: String(fd.get('descripcion') ?? '') }
      } else if (tab === 'zonas') {
        payload = { nombre: String(fd.get('nombre') ?? ''), cobertura: String(fd.get('cobertura') ?? '') }
      } else if (tab === 'estados') {
        payload = action.kind === 'create'
          ? {
              entidad: String(fd.get('entidad') ?? 'reporte'),
              codigo: String(fd.get('codigo') ?? ''),
              nombre: String(fd.get('nombre') ?? ''),
              descripcion: String(fd.get('descripcion') ?? ''),
              es_inicial: fd.get('es_inicial') === 'on',
              es_final: fd.get('es_final') === 'on',
            }
          : {
              nombre: String(fd.get('nombre') ?? ''),
              descripcion: String(fd.get('descripcion') ?? ''),
              es_inicial: fd.get('es_inicial') === 'on',
              es_final: fd.get('es_final') === 'on',
            }
      } else if (tab === 'acuerdos') {
        const catVal = String(fd.get('categoria_id') ?? '')
        payload = {
          nombre: String(fd.get('nombre') ?? ''),
          categoria_id: catVal || null,
          prioridad_id: String(fd.get('prioridad_id') ?? ''),
          tiempo_respuesta_horas: Number(fd.get('tiempo_respuesta_horas')),
          tiempo_resolucion_horas: Number(fd.get('tiempo_resolucion_horas')),
        }
      } else if (tab === 'tipos-evidencia') {
        payload = {
          nombre: String(fd.get('nombre') ?? ''),
          descripcion: String(fd.get('descripcion') ?? ''),
          mime_permitidos: String(fd.get('mime_permitidos') ?? 'image/jpeg,image/png'),
          tamano_max_mb: Number(fd.get('tamano_max_mb')),
        }
      } else if (tab === 'capacidades') {
        payload = { nombre: String(fd.get('nombre') ?? ''), especialidad: String(fd.get('especialidad') ?? '') }
      } else if (tab === 'cuadrillas') {
        payload = {
          nombre: String(fd.get('nombre') ?? ''),
          area_responsable_id: String(fd.get('area_responsable_id') ?? ''),
          zona_id: String(fd.get('zona_id') ?? ''),
          capacidad_ids: capIds,
          miembros: memIds.map(uid => ({ usuario_id: uid, es_lider: uid === leaderId })),
        }
      }

      if (action.kind === 'create') {
        await createParam(tab, payload)
        onSaved('Registro creado.')
      } else if (item) {
        await editParam(tab, item.id, payload)
        onSaved('Registro actualizado.')
      }
    } catch (err) {
      if (err instanceof ParamRequestError && (err.status === 401 || err.status === 403)) {
        onBlocked(err.status)
        return
      }
      setError(errMsg(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <ParamDialog title={title} busy={busy} onClose={onClose}>
      <form onSubmit={submit} noValidate>
        {error && <p className="accounts-error" role="alert">{error}</p>}
        {action.kind === 'toggle' && item ? (
          <p className="accounts-confirm">
            {item.activo
              ? `¿Desactivar "${item.nombre}"? Se conservarán sus referencias históricas.`
              : `¿Activar "${item.nombre}" para su uso operativo?`}
          </p>
        ) : (
          <>
            <div className="field">
              <label htmlFor="p-nombre">Nombre</label>
              <input id="p-nombre" name="nombre" required minLength={2} defaultValue={item?.nombre ?? ''} />
            </div>

            {(tab === 'categorias' || tab === 'areas-responsables' || tab === 'prioridades' || tab === 'estados' || tab === 'tipos-evidencia') && (
              <div className="field">
                <label htmlFor="p-desc">Descripción</label>
                <input id="p-desc" name="descripcion" defaultValue={String(item?.descripcion ?? '')} />
              </div>
            )}

            {tab === 'prioridades' && (
              <div className="field">
                <label htmlFor="p-nivel">Nivel (1 = mayor prioridad)</label>
                <input id="p-nivel" name="nivel" type="number" min={1} max={100} required defaultValue={Number(item?.nivel ?? 1)} />
              </div>
            )}

            {tab === 'zonas' && (
              <div className="field">
                <label htmlFor="p-cob">Cobertura</label>
                <input id="p-cob" name="cobertura" defaultValue={String(item?.cobertura ?? '')} />
              </div>
            )}

            {tab === 'estados' && (
              <>
                {action.kind === 'create' && (
                  <>
                    <div className="field">
                      <label htmlFor="p-ent">Entidad</label>
                      <select id="p-ent" name="entidad" defaultValue="reporte">
                        <option value="reporte">Reporte</option>
                        <option value="orden">Orden de trabajo</option>
                        <option value="actividad">Actividad</option>
                      </select>
                    </div>
                    <div className="field">
                      <label htmlFor="p-cod">Código interno</label>
                      <input id="p-cod" name="codigo" required minLength={2} placeholder="ej. en_revision" />
                    </div>
                  </>
                )}
                <label className="param-check-row">
                  <input type="checkbox" name="es_inicial" defaultChecked={Boolean(item?.es_inicial)} /> Es estado inicial
                </label>
                <label className="param-check-row">
                  <input type="checkbox" name="es_final" defaultChecked={Boolean(item?.es_final)} /> Es estado final
                </label>
              </>
            )}

            {tab === 'acuerdos' && (
              <>
                <div className="field">
                  <label htmlFor="p-cat">Categoría (opcional)</label>
                  <select id="p-cat" name="categoria_id" defaultValue={String(item?.categoria_id ?? '')}>
                    <option value="">General (todas)</option>
                    {refs.categorias.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="p-prio">Prioridad</label>
                  <select id="p-prio" name="prioridad_id" required defaultValue={String(item?.prioridad_id ?? refs.prioridades[0]?.id ?? '')}>
                    {refs.prioridades.map(p => <option key={p.id} value={p.id}>{p.nombre} (Nivel {String(p.nivel)})</option>)}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="p-resp">Tiempo respuesta (horas)</label>
                  <input id="p-resp" name="tiempo_respuesta_horas" type="number" min={1} required defaultValue={Number(item?.tiempo_respuesta_horas ?? 4)} />
                </div>
                <div className="field">
                  <label htmlFor="p-res">Tiempo resolución (horas)</label>
                  <input id="p-res" name="tiempo_resolucion_horas" type="number" min={1} required defaultValue={Number(item?.tiempo_resolucion_horas ?? 24)} />
                </div>
              </>
            )}

            {tab === 'tipos-evidencia' && (
              <>
                <div className="field">
                  <label htmlFor="p-mime">Tipos MIME permitidos</label>
                  <input id="p-mime" name="mime_permitidos" required defaultValue={String(item?.mime_permitidos ?? 'image/jpeg,image/png')} />
                </div>
                <div className="field">
                  <label htmlFor="p-mb">Tamaño máximo (MB)</label>
                  <input id="p-mb" name="tamano_max_mb" type="number" min={1} max={50} required defaultValue={Number(item?.tamano_max_mb ?? 10)} />
                </div>
              </>
            )}

            {tab === 'capacidades' && (
              <div className="field">
                <label htmlFor="p-esp">Especialidad</label>
                <input id="p-esp" name="especialidad" defaultValue={String(item?.especialidad ?? '')} />
              </div>
            )}

            {tab === 'cuadrillas' && (
              <>
                <div className="field">
                  <label htmlFor="p-area">Área responsable</label>
                  <select id="p-area" name="area_responsable_id" required defaultValue={String(squad?.area_responsable_id ?? refs.areas[0]?.id ?? '')}>
                    {refs.areas.map(a => <option key={a.id} value={a.id}>{a.nombre}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="p-zona">Zona de atención</label>
                  <select id="p-zona" name="zona_id" required defaultValue={String(squad?.zona_id ?? refs.zonas[0]?.id ?? '')}>
                    {refs.zonas.map(z => <option key={z.id} value={z.id}>{z.nombre}</option>)}
                  </select>
                </div>
                <p style={{ fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Capacidades</p>
                <div className="param-checklist">
                  {refs.capacidades.length === 0 ? <small>No hay capacidades activas.</small> : refs.capacidades.map(c => (
                    <label key={c.id} className="param-check-row">
                      <input type="checkbox" checked={capIds.includes(c.id)} onChange={e => {
                        setCapIds(prev => e.target.checked ? [...prev, c.id] : prev.filter(x => x !== c.id))
                      }} />
                      {c.nombre}
                    </label>
                  ))}
                </div>
                <p style={{ fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Miembros (cuentas rol cuadrilla)</p>
                <div className="param-checklist">
                  {refs.miembros.length === 0 ? <small>No hay cuentas de cuadrilla activas.</small> : refs.miembros.map(m => (
                    <label key={m.id} className="param-check-row">
                      <input type="checkbox" checked={memIds.includes(m.id)} onChange={e => {
                        setMemIds(prev => e.target.checked ? [...prev, m.id] : prev.filter(x => x !== m.id))
                      }} />
                      {m.nombre} ({m.correo})
                    </label>
                  ))}
                </div>
                {memIds.length > 0 && (
                  <div className="field">
                    <label htmlFor="p-lider">Líder de cuadrilla</label>
                    <select id="p-lider" value={leaderId} onChange={e => setLeaderId(e.target.value)}>
                      <option value="">Sin líder asignado</option>
                      {refs.miembros.filter(m => memIds.includes(m.id)).map(m => (
                        <option key={m.id} value={m.id}>{m.nombre}</option>
                      ))}
                    </select>
                  </div>
                )}
              </>
            )}
          </>
        )}
        <div className="accounts-actions">
          <button type="button" className="secondary-button" disabled={busy} onClick={onClose}>Cancelar</button>
          <button type="submit" className="submit-button" disabled={busy}>
            {busy ? 'Guardando…' : action.kind === 'toggle' ? (item?.activo ? 'Desactivar' : 'Activar') : 'Guardar'}
          </button>
        </div>
      </form>
    </ParamDialog>
  )
}

export default function Parametrizacion() {
  const [tab, setTab] = useState<ParamTab>('categorias')
  const [page, setPage] = useState<PageState>({ kind: 'loading' })
  const [action, setAction] = useState<Action | null>(null)
  const [notice, setNotice] = useState('')
  const heading = useRef<HTMLHeadingElement>(null)

  async function fetchTabData(activeTab: ParamTab): Promise<PageState> {
    try {
      const mainRes = await listParam(activeTab)
      let refs = emptyRefs
      if (activeTab === 'acuerdos') {
        const [cats, prios] = await Promise.all([listParam('categorias', true), listParam('prioridades', true)])
        refs = { ...emptyRefs, categorias: cats.items, prioridades: prios.items }
      } else if (activeTab === 'cuadrillas') {
        const [areas, zonas, caps, mems] = await Promise.all([
          listParam('areas-responsables', true), listParam('zonas', true),
          listParam('capacidades', true), listAvailableMembers(),
        ])
        refs = { ...emptyRefs, areas: areas.items, zonas: zonas.items, capacidades: caps.items, miembros: mems.items }
      }
      return { kind: 'ready', items: mainRes.items, refs }
    } catch (err) {
      if (err instanceof ParamRequestError && (err.status === 401 || err.status === 403)) {
        return { kind: 'blocked', status: err.status }
      }
      return { kind: 'error' }
    }
  }

  async function load(activeTab: ParamTab) {
    setPage({ kind: 'loading' })
    setPage(await fetchTabData(activeTab))
  }

  useEffect(() => {
    let active = true
    fetchTabData(tab).then(next => {
      if (active) setPage(next)
    })
    return () => { active = false }
  }, [tab])

  function detailCells(item: BaseCatalogItem): string {
    if (tab === 'prioridades') return `Nivel ${String(item.nivel)} · ${String(item.descripcion ?? '')}`
    if (tab === 'zonas') return String(item.cobertura ?? '')
    if (tab === 'estados') return `${String(item.entidad)} · ${String(item.codigo)}${item.es_inicial ? ' · Inicial' : ''}${item.es_final ? ' · Final' : ''}`
    if (tab === 'acuerdos') return `${String(item.categoria_nombre ?? 'General')} · ${String(item.prioridad_nombre)} · Resp ${String(item.tiempo_respuesta_horas)}h / Res ${String(item.tiempo_resolucion_horas)}h`
    if (tab === 'tipos-evidencia') return `${String(item.mime_permitidos)} · Máx ${String(item.tamano_max_mb)} MB`
    if (tab === 'capacidades') return String(item.especialidad ?? '')
    if (tab === 'cuadrillas') {
      const q = item as CuadrillaItem
      return `${q.area_responsable_nombre} · ${q.zona_nombre} · ${q.capacidades.length} cap. · ${q.miembros.length} ${q.miembros.length === 1 ? 'miembro' : 'miembros'}`
    }
    return String(item.descripcion ?? '')
  }

  const currentTab = TABS.find(t => t.id === tab)!
  return (
    <div className="accounts-shell">
      <a className="skip-link" href="#contenido">Ir al contenido</a>
      <aside className="accounts-sidebar">
        <a className="brand" href="/" aria-label="SGIP, inicio"><span className="logo" aria-hidden="true">↗</span> SGIP</a>
        <nav aria-label="Administración">
          <a className="param-nav-link" href="?vista=cuentas">Cuentas</a>
          <a className="accounts-current" href="?vista=parametrizacion" aria-current="page">Parametrización</a>
        </nav>
        <a className="accounts-profile" href="?vista=ingresar">Mi sesión</a>
      </aside>
      <main id="contenido" className="accounts-content">
        <p className="eyebrow">Administración · {currentTab.rf}</p>
        <div className="accounts-heading">
          <h1 ref={heading} tabIndex={-1}>Parametrización operativa</h1>
          {page.kind === 'ready' && (
            <button className="submit-button" type="button" onClick={() => setAction({ kind: 'create' })}>Nuevo registro</button>
          )}
        </div>
        <div className="param-tabs" role="tablist" aria-label="Catálogos de parametrización">
          {TABS.map(t => (
            <button key={t.id} type="button" role="tab" className="param-tab"
              aria-selected={tab === t.id} onClick={() => { setNotice(''); setPage({ kind: 'loading' }); setTab(t.id) }}>
              {t.label}
            </button>
          ))}
        </div>
        <p className="accounts-notice" role="status">{notice}</p>
        <section className="accounts-card" aria-label={currentTab.label}>
          {page.kind === 'loading' && <p className="accounts-message" role="status">Cargando {currentTab.label.toLowerCase()}…</p>}
          {page.kind === 'blocked' && (
            <div className="accounts-message">
              <p role="alert">{page.status === 401
                ? 'Tu sesión ya no está disponible. Ingresa de nuevo para continuar.'
                : 'Tu cuenta no tiene permiso para administrar la parametrización desde este canal.'}</p>
              <a href="?vista=ingresar">{page.status === 401 ? 'Iniciar sesión' : 'Volver a mi sesión'}</a>
            </div>
          )}
          {page.kind === 'error' && (
            <div className="accounts-message">
              <p role="alert">No pudimos cargar el catálogo. Revisa tu conexión e intenta de nuevo.</p>
              <button className="secondary-button" type="button" onClick={() => load(tab)}>Volver a cargar</button>
            </div>
          )}
          {page.kind === 'ready' && (
            page.items.length === 0 ? (
              <p className="accounts-message" role="status">Aún no hay registros en {currentTab.label.toLowerCase()}.</p>
            ) : (
              <div className="accounts-table-wrap">
                <table className="accounts-table">
                  <thead>
                    <tr>
                      <th>Nombre</th>
                      <th>Detalle</th>
                      <th>Estado</th>
                      <th>Acciones</th>
                    </tr>
                  </thead>
                  <tbody>
                    {page.items.map(item => (
                      <tr key={item.id}>
                        <td><strong>{item.nombre}</strong></td>
                        <td>{detailCells(item) || '—'}</td>
                        <td>
                          <span className={`accounts-pill ${item.activo ? 'active' : 'inactive'}`}>
                            {item.activo ? 'Activo' : 'Inactivo'}
                          </span>
                        </td>
                        <td>
                          <div className="accounts-row-actions">
                            <button type="button" className="secondary-button" onClick={() => setAction({ kind: 'edit', item })}>Editar</button>
                            <button type="button" className="secondary-button" onClick={() => setAction({ kind: 'toggle', item })}>
                              {item.activo ? 'Desactivar' : 'Activar'}
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          )}
        </section>
        {action && page.kind === 'ready' && (
          <ParamEditor tab={tab} action={action} refs={page.refs} onClose={() => setAction(null)}
            onSaved={msg => { setAction(null); setNotice(msg); load(tab); requestAnimationFrame(() => heading.current?.focus()) }}
            onBlocked={status => { setAction(null); setPage({ kind: 'blocked', status }) }} />
        )}
      </main>
    </div>
  )
}
