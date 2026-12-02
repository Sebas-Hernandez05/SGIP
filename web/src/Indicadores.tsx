import { useEffect, useState } from 'react'
import { IndicatorsRequestError, evaluateOverdueAlerts, fetchIndicators } from './indicadoresApi'
import type { IndicadoresFiltros, IndicadoresPanel, MetricaTiempo } from './indicadoresApi'
import './Accounts.css'

type PageState =
  | { kind: 'loading' }
  | { kind: 'ready'; data: IndicadoresPanel }
  | { kind: 'blocked'; status: 401 | 403 }
  | { kind: 'error'; message: string }

const dateFmt = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Bogota' })

function formatHours(m: MetricaTiempo): string {
  if (m.promedio_horas === null) return 'Sin datos completos'
  return `${m.promedio_horas.toFixed(2)} h`
}

function BarDistribution({
  title,
  items,
}: {
  title: string
  items: Array<{ key: string; label: string; value: number; extra?: string }>
}) {
  const max = Math.max(1, ...items.map(i => i.value))
  if (items.length === 0) {
    return <p className="field-help">No hay datos disponibles para {title.toLowerCase()} con los filtros actuales.</p>
  }
  return (
    <div style={{ display: 'grid', gap: '0.6rem' }}>
      {items.map(item => {
        const pct = Math.round((item.value / max) * 100)
        return (
          <div key={item.key} style={{ display: 'grid', gap: '0.2rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.92rem' }}>
              <span><strong>{item.label}</strong></span>
              <span>{item.value}{item.extra ? ` · ${item.extra}` : ''}</span>
            </div>
            <div
              role="img"
              aria-label={`${item.label}: ${item.value}${item.extra ? `, ${item.extra}` : ''}`}
              style={{
                background: '#edf0df',
                border: '1px solid #c8d2bc',
                borderRadius: '4px',
                height: '12px',
                overflow: 'hidden',
              }}
            >
              <div
                style={{
                  width: `${pct}%`,
                  height: '100%',
                  background: 'repeating-linear-gradient(45deg, #254b3e, #254b3e 6px, #376b59 6px, #376b59 12px)',
                }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}

export default function Indicadores() {
  const [filtros, setFiltros] = useState<IndicadoresFiltros>({})
  const [state, setState] = useState<PageState>({ kind: 'loading' })
  const [reloadTick, setReloadTick] = useState(0)
  const [evaluating, setEvaluating] = useState(false)
  const [evalNotice, setEvalNotice] = useState('')
  const [evalError, setEvalError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    fetchIndicators(filtros, controller.signal)
      .then(data => {
        if (active) setState({ kind: 'ready', data })
      })
      .catch(err => {
        if (!active) return
        if (err instanceof IndicatorsRequestError && (err.status === 401 || err.status === 403)) {
          setState({ kind: 'blocked', status: err.status })
        } else {
          setState({ kind: 'error', message: err instanceof Error ? err.message : 'Error consultando indicadores.' })
        }
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [filtros, reloadTick])

  async function runEvaluation() {
    setEvaluating(true)
    setEvalError('')
    setEvalNotice('')
    try {
      const res = await evaluateOverdueAlerts()
      setEvalNotice(
        `Evaluación completada: ${res.ordenes_vencidas_detectadas} órdenes vencidas detectadas, ` +
        `${res.notificaciones_nuevas} alertas nuevas emitidas (${res.destinatarios_notificados} destinatarios).`,
      )
      setReloadTick(v => v + 1)
    } catch (err) {
      setEvalError(err instanceof Error ? err.message : 'No se pudo ejecutar la evaluación de vencimientos.')
    } finally {
      setEvaluating(false)
    }
  }

  return (
    <>
      <a className="skip-link" href="#contenido">Ir al contenido</a>
      <header className="accounts-topbar">
        <a className="brand" href="/" aria-label="SGIP, inicio"><span className="logo" aria-hidden="true">↗</span> SGIP</a>
        <nav aria-label="Navegación interna" className="accounts-nav">
          <a className="accounts-profile" href="?vista=gestion-reportes">Gestión de reportes</a>
          <a className="accounts-profile" href="?vista=ordenes">Órdenes de trabajo</a>
          <a className="accounts-current" href="?vista=indicadores" aria-current="page">Indicadores</a>
          <a className="accounts-profile" href="?vista=notificaciones">Notificaciones</a>
          <a className="accounts-profile" href="?vista=ingresar">Mi sesión</a>
        </nav>
      </header>
      <main id="contenido" className="accounts-layout">
        <section className="accounts-panel" aria-labelledby="ind-title">
          <p className="eyebrow">UIW-11 · RF-054–059, CU-19, CU-26</p>
          <h1 id="ind-title">Panel de indicadores y casos vencidos</h1>

          {state.kind === 'loading' && <p role="status">Cargando indicadores operativos desde PostgreSQL…</p>}

          {state.kind === 'blocked' && (
            <div className="error-summary" role="alert">
              <p>{state.status === 401 ? 'Debes iniciar sesión para consultar indicadores.' : 'Tu rol actual no tiene permiso para consultar el panel de indicadores.'}</p>
              <p><a href="?vista=ingresar">Ir a iniciar sesión</a></p>
            </div>
          )}

          {state.kind === 'error' && (
            <div className="error-summary" role="alert">
              <p>{state.message}</p>
              <button type="button" className="secondary-button" onClick={() => setReloadTick(v => v + 1)}>Reintentar</button>
            </div>
          )}

          {state.kind === 'ready' && (
            <>
              <p className="field-help">
                Última consulta: {dateFmt.format(new Date(state.data.evaluado_en))} · Evaluación automática cada {state.data.intervalo_evaluacion_segundos} s.
              </p>

              <form
                aria-label="Filtros del panel de indicadores"
                style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.75rem', marginBottom: '1rem' }}
                onSubmit={e => e.preventDefault()}
              >
                <div className="field">
                  <label htmlFor="f-cat">Categoría</label>
                  <select
                    id="f-cat"
                    value={filtros.categoria_id ?? ''}
                    onChange={e => setFiltros(f => ({ ...f, categoria_id: e.target.value || undefined }))}
                  >
                    <option value="">Todas</option>
                    {state.data.filtros_disponibles.categorias.map(c => (
                      <option key={c.id ?? c.nombre} value={c.id ?? ''}>{c.nombre}</option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="f-zona">Zona</label>
                  <select
                    id="f-zona"
                    value={filtros.zona_id ?? ''}
                    onChange={e => setFiltros(f => ({ ...f, zona_id: e.target.value || undefined }))}
                  >
                    <option value="">Todas</option>
                    {state.data.filtros_disponibles.zonas.map(z => (
                      <option key={z.id ?? z.nombre} value={z.id ?? ''}>{z.nombre}</option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="f-estado">Estado</label>
                  <select
                    id="f-estado"
                    value={filtros.estado_codigo ?? ''}
                    onChange={e => setFiltros(f => ({ ...f, estado_codigo: e.target.value || undefined }))}
                  >
                    <option value="">Todos</option>
                    {state.data.filtros_disponibles.estados.map(es => (
                      <option key={es.codigo ?? es.nombre} value={es.codigo ?? ''}>{es.nombre}</option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="f-prio">Prioridad</label>
                  <select
                    id="f-prio"
                    value={filtros.prioridad_id ?? ''}
                    onChange={e => setFiltros(f => ({ ...f, prioridad_id: e.target.value || undefined }))}
                  >
                    <option value="">Todas</option>
                    {state.data.filtros_disponibles.prioridades.map(p => (
                      <option key={p.id ?? p.nombre} value={p.id ?? ''}>{p.nombre}</option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="f-desde">Desde</label>
                  <input
                    id="f-desde"
                    type="date"
                    value={filtros.fecha_desde ?? ''}
                    max={filtros.fecha_hasta || undefined}
                    onChange={e => setFiltros(f => ({ ...f, fecha_desde: e.target.value || undefined }))}
                  />
                </div>

                <div className="field">
                  <label htmlFor="f-hasta">Hasta</label>
                  <input
                    id="f-hasta"
                    type="date"
                    value={filtros.fecha_hasta ?? ''}
                    min={filtros.fecha_desde || undefined}
                    onChange={e => setFiltros(f => ({ ...f, fecha_hasta: e.target.value || undefined }))}
                  />
                </div>

                <div className="field" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingTop: '1.4rem' }}>
                  <input
                    id="f-vencidos"
                    type="checkbox"
                    checked={Boolean(filtros.solo_vencidos)}
                    onChange={e => setFiltros(f => ({ ...f, solo_vencidos: e.target.checked || undefined }))}
                  />
                  <label htmlFor="f-vencidos" style={{ margin: 0 }}>Solo casos vencidos</label>
                </div>

                <div style={{ display: 'flex', alignItems: 'end', gap: '0.5rem' }}>
                  <button type="button" className="secondary-button" onClick={() => setFiltros({})}>
                    Limpiar filtros
                  </button>
                </div>
              </form>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.75rem', marginBottom: '1.25rem' }}>
                <article style={{ border: '1px solid #c8d2bc', borderRadius: '8px', padding: '0.75rem', background: '#f8faf3' }}>
                  <p className="field-help" style={{ margin: 0 }}>Total reportes</p>
                  <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: '0.2rem 0 0' }}>{state.data.totales.total_reportes}</p>
                </article>
                <article style={{ border: '1px solid #c8d2bc', borderRadius: '8px', padding: '0.75rem', background: '#f8faf3' }}>
                  <p className="field-help" style={{ margin: 0 }}>Abiertos</p>
                  <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: '0.2rem 0 0' }}>{state.data.totales.reportes_abiertos}</p>
                </article>
                <article style={{ border: '1px solid #c8d2bc', borderRadius: '8px', padding: '0.75rem', background: '#f8faf3' }}>
                  <p className="field-help" style={{ margin: 0 }}>Sin orden</p>
                  <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: '0.2rem 0 0' }}>{state.data.totales.reportes_sin_orden}</p>
                </article>
                <article style={{ border: '1px solid #b5544a', borderRadius: '8px', padding: '0.75rem', background: '#fff5f4' }}>
                  <p className="field-help" style={{ margin: 0 }}>Casos vencidos</p>
                  <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: '0.2rem 0 0' }}>{state.data.totales.casos_vencidos}</p>
                </article>
                <article style={{ border: '1px solid #b5544a', borderRadius: '8px', padding: '0.75rem', background: '#fff5f4' }}>
                  <p className="field-help" style={{ margin: 0 }}>Órdenes vencidas</p>
                  <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: '0.2rem 0 0' }}>{state.data.totales.ordenes_vencidas}</p>
                </article>
              </div>

              <section aria-labelledby="tiempos-title" style={{ marginBottom: '1.5rem' }}>
                <h2 id="tiempos-title">Tiempos de atención (RF-057)</h2>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem' }}>
                  {[
                    { label: 'Primera atención', m: state.data.tiempos_atencion.primera_atencion_horas },
                    { label: 'Resolución confirmada', m: state.data.tiempos_atencion.resolucion_horas },
                    { label: 'Cierre explícito', m: state.data.tiempos_atencion.cierre_horas },
                    { label: 'Actividad efectiva (sin pausas)', m: state.data.tiempos_atencion.actividad_efectiva_horas },
                  ].map(item => (
                    <article key={item.label} style={{ border: '1px solid #c8d2bc', borderRadius: '8px', padding: '0.75rem' }}>
                      <p style={{ margin: 0, fontWeight: 600 }}>{item.label}</p>
                      <p style={{ fontSize: '1.25rem', fontWeight: 700, margin: '0.25rem 0' }}>{formatHours(item.m)}</p>
                      <p className="field-help" style={{ margin: 0 }}>
                        Incluidos: {item.m.incluidos} · Excluidos (sin evento final): {item.m.excluidos}
                      </p>
                    </article>
                  ))}
                </div>
              </section>

              <section aria-labelledby="estados-title" style={{ marginBottom: '1.5rem' }}>
                <h2 id="estados-title">Distribución por estado</h2>
                <BarDistribution
                  title="Distribución por estado"
                  items={state.data.por_estado.map(e => ({ key: e.codigo, label: e.nombre, value: e.cantidad }))}
                />
              </section>

              <section aria-labelledby="cat-title" style={{ marginBottom: '1.5rem' }}>
                <h2 id="cat-title">Agrupación por categoría (RF-055)</h2>
                <BarDistribution
                  title="Categorías"
                  items={state.data.por_categoria.map(c => ({
                    key: c.categoria_id ?? c.nombre,
                    label: c.nombre,
                    value: c.total,
                    extra: `${c.abiertos} abiertos · ${c.vencidos} vencidos`,
                  }))}
                />
                {state.data.por_categoria.length > 0 && (
                  <table className="accounts-table" style={{ marginTop: '0.75rem' }}>
                    <thead>
                      <tr><th>Categoría</th><th>Total</th><th>Abiertos</th><th>Vencidos</th></tr>
                    </thead>
                    <tbody>
                      {state.data.por_categoria.map(c => (
                        <tr key={c.categoria_id ?? c.nombre}>
                          <td>{c.nombre}</td><td>{c.total}</td><td>{c.abiertos}</td><td>{c.vencidos}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>

              <section aria-labelledby="zona-title" style={{ marginBottom: '1.5rem' }}>
                <h2 id="zona-title">Agrupación por zona (RF-056)</h2>
                <BarDistribution
                  title="Zonas"
                  items={state.data.por_zona.map(z => ({
                    key: z.zona_id ?? z.nombre,
                    label: z.nombre,
                    value: z.total,
                    extra: `${z.abiertos} abiertos · ${z.vencidos} vencidos`,
                  }))}
                />
                {state.data.por_zona.length > 0 && (
                  <table className="accounts-table" style={{ marginTop: '0.75rem' }}>
                    <thead>
                      <tr><th>Zona</th><th>Total</th><th>Abiertos</th><th>Vencidos</th></tr>
                    </thead>
                    <tbody>
                      {state.data.por_zona.map(z => (
                        <tr key={z.zona_id ?? z.nombre}>
                          <td>{z.nombre}</td><td>{z.total}</td><td>{z.abiertos}</td><td>{z.vencidos}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>

              <section aria-labelledby="vencidos-title">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <h2 id="vencidos-title">Casos vencidos ({state.data.casos_vencidos.length})</h2>
                  <button type="button" className="submit-button" disabled={evaluating} onClick={() => void runEvaluation()}>
                    {evaluating ? 'Evaluando vencimientos…' : 'Evaluar vencimientos y emitir alertas'}
                  </button>
                </div>
                {evalNotice && <p role="status" className="success-panel" style={{ padding: '0.6rem', marginTop: '0.5rem' }}>{evalNotice}</p>}
                {evalError && <p role="alert" className="error-summary">{evalError}</p>}

                {state.data.casos_vencidos.length === 0 ? (
                  <p className="field-help">No hay casos vencidos con los filtros actuales.</p>
                ) : (
                  <table className="accounts-table" style={{ marginTop: '0.75rem' }}>
                    <thead>
                      <tr>
                        <th>Reporte</th>
                        <th>Categoría / Zona</th>
                        <th>Órdenes vencidas</th>
                        <th>Retraso</th>
                        <th>Acciones</th>
                      </tr>
                    </thead>
                    <tbody>
                      {state.data.casos_vencidos.map(caso => (
                        <tr key={caso.reporte_id}>
                          <td>
                            <strong>{caso.codigo}</strong><br />
                            <small>{caso.ubicacion_texto} ({caso.estado_codigo})</small>
                          </td>
                          <td>
                            {caso.categoria_nombre ?? 'Sin clasificar'}<br />
                            <small>{caso.zona_nombre ?? 'Sin zona'} · {caso.prioridad_nombre ?? 'Sin prioridad'}</small>
                          </td>
                          <td>
                            {caso.ordenes_vencidas.map(o => (
                              <div key={o.orden_id}>
                                <strong>{o.codigo}</strong> ({o.estado_codigo}) · {o.cuadrilla_nombre ?? 'Sin cuadrilla'}
                              </div>
                            ))}
                          </td>
                          <td>{caso.horas_vencido.toFixed(1)} h</td>
                          <td>
                            <a href="?vista=gestion-reportes">Ver reporte</a>
                            {' · '}
                            <a href="?vista=ordenes">Ver órdenes</a>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>
            </>
          )}
        </section>
      </main>
    </>
  )
}
