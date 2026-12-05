import { useEffect, useRef, useState } from 'react'
import { NotificationRequestError, listNotifications, readNotification } from './notificacionesApi'
import type { Notificacion, PaginaNotificaciones } from './notificacionesApi'
import { requestSession } from './session'
import type { Session } from './session'
import './Accounts.css'
import './Notificaciones.css'

const PAGE_SIZE = 20
const dateFmt = new Intl.DateTimeFormat('es-CO', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Bogota',
})
const titles: Record<string, string> = {
  CAMBIO_ESTADO: 'Cambio de estado del reporte',
  CIERRE: 'Reporte cerrado',
  SOLICITUD_INFORMACION: 'Solicitud de información',
  VENCIMIENTO: 'Alerta de caso vencido',
}

type Role = Session['usuario']['rol']
type LoadState =
  | { kind: 'loading' }
  | { kind: 'ready'; data: PaginaNotificaciones; role: Role }
  | { kind: 'blocked'; status: 401 | 403 }
  | { kind: 'error' }

function reportView(role: Role) {
  if (role === 'ciudadano') return 'reportes'
  if (role === 'funcionario' || role === 'administrador') return 'gestion-reportes'
  return null
}

export default function Notificaciones() {
  const [page, setPage] = useState<LoadState>({ kind: 'loading' })
  const [onlyUnread, setOnlyUnread] = useState(false)
  const [offset, setOffset] = useState(0)
  const [refresh, setRefresh] = useState(0)
  const [reading, setReading] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const marking = useRef(false)
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    async function load() {
      try {
        const { session, status } = await requestSession({ method: 'GET' }, controller)
        if (!active) return
        if (!session) {
          setPage(status === 401 || status === 403 ? { kind: 'blocked', status } : { kind: 'error' })
          return
        }
        const data = await listNotifications(onlyUnread, PAGE_SIZE, offset, controller.signal)
        if (active) setPage({ kind: 'ready', data, role: session.usuario.rol })
      } catch (err) {
        if (!active) return
        if (err instanceof NotificationRequestError && (err.status === 401 || err.status === 403)) {
          setPage({ kind: 'blocked', status: err.status })
        } else {
          setPage({ kind: 'error' })
        }
      }
    }
    void load()
    return () => {
      active = false
      controller.abort()
    }
  }, [offset, onlyUnread, refresh])

  function reload() {
    setPage({ kind: 'loading' })
    setRefresh(value => value + 1)
  }

  async function mark(item: Notificacion) {
    if (item.leida_en || marking.current || page.kind !== 'ready') return
    marking.current = true
    setReading(true)
    setError('')
    setNotice('')
    try {
      await readNotification(item.id)
      setNotice('Notificación marcada como leída.')
      heading.current?.focus()
      if (onlyUnread && page.data.items.length === 1 && offset > 0) {
        setOffset(offset - PAGE_SIZE)
      }
      reload()
    } catch (err) {
      if (err instanceof NotificationRequestError && (err.status === 401 || err.status === 403)) {
        setPage({ kind: 'blocked', status: err.status })
      } else {
        setError(err instanceof NotificationRequestError && err.status === 404
          ? 'La notificación no está disponible.'
          : 'No pudimos marcar la notificación como leída. Intenta de nuevo.')
      }
    } finally {
      marking.current = false
      setReading(false)
    }
  }

  const reports = page.kind === 'ready' ? reportView(page.role) : null

  return (
    <div className="accounts-shell">
      <a className="skip-link" href="#contenido">Ir al contenido</a>
      <aside className="accounts-sidebar">
        <a className="brand" href="/" aria-label="SGIP, inicio"><span className="logo" aria-hidden="true">↗</span> SGIP</a>
        <nav aria-label="Navegación de SGIP">
          {reports && <a className="accounts-profile" href={`?vista=${reports}`}>{reports === 'reportes' ? 'Mis reportes' : 'Gestión de reportes'}</a>}
          <a className="accounts-current" href="?vista=notificaciones" aria-current="page">Notificaciones</a>
        </nav>
        <a className="accounts-profile" href="?vista=ingresar">Mi sesión</a>
      </aside>
      <main id="contenido" className="accounts-content">
        <header className="accounts-heading">
          <h1 tabIndex={-1} ref={heading}>Notificaciones</h1>
          {page.kind === 'ready' && <span className="accounts-status accounts-status-activo" role="status">{page.data.total_no_leidas} sin leer</span>}
        </header>
        <p className="accounts-notice" role="status">{notice}</p>
        {error && <p className="accounts-error" role="alert">{error}</p>}
        <section className="accounts-card" aria-label="Buzón de notificaciones" aria-busy={page.kind === 'loading'}>
          {page.kind === 'loading' && <p className="accounts-message" role="status">Cargando notificaciones…</p>}
          {page.kind === 'blocked' && <div className="accounts-message">
            <p role="alert">{page.status === 401 ? 'Ingresa nuevamente para consultar tus notificaciones.' : 'Tu sesión no tiene permiso para consultar este buzón.'}</p>
            <a href="?vista=ingresar">Ir a mi sesión</a>
          </div>}
          {page.kind === 'error' && <div className="accounts-message">
            <p role="alert">No pudimos cargar las notificaciones.</p>
            <button type="button" className="secondary-button" onClick={reload}>Reintentar</button>
          </div>}
          {page.kind === 'ready' && <>
            <div className="notice-inbox-filters">
              <label>
                <input type="checkbox" checked={onlyUnread} disabled={reading} onChange={event => {
                  setOnlyUnread(event.target.checked)
                  setOffset(0)
                  setNotice('')
                  setError('')
                  reload()
                }} />
                Mostrar solo las no leídas
              </label>
            </div>
            {page.data.items.length === 0 ? <p className="accounts-message">
              {onlyUnread ? 'No tienes notificaciones sin leer.' : 'Todavía no tienes notificaciones.'}
            </p> : <ul className="notice-inbox-list">
              {page.data.items.map(item => <li key={item.id}>
                <article className="notice-inbox-item">
                  <header>
                    <span className={`accounts-status accounts-status-${item.leida_en ? 'inactivo' : 'activo'}`}>{item.leida_en ? 'Leída' : 'Sin leer'}</span>
                    <time dateTime={item.creada_en}>{dateFmt.format(new Date(item.creada_en))}</time>
                  </header>
                  <h2>{titles[item.tipo] ?? 'Aviso de SGIP'}</h2>
                  <p>{item.mensaje}</p>
                  {item.leida_en && <small>Leída el <time dateTime={item.leida_en}>{dateFmt.format(new Date(item.leida_en))}</time></small>}
                  <div className="notice-inbox-actions">
                    {reports && item.reporte_id && <a className="secondary-button" href={`?vista=${reports}&reporte_id=${encodeURIComponent(item.reporte_id)}`}>Ver detalle del reporte</a>}
                    {reports === 'gestion-reportes' && item.orden_id && <a className="secondary-button" href="?vista=ordenes">Ver órdenes</a>}
                    {reports === 'gestion-reportes' && item.tipo === 'VENCIMIENTO' && <a className="secondary-button" href="?vista=indicadores">Ir a indicadores</a>}
                    {!item.leida_en && <button type="button" className="secondary-button" disabled={reading} onClick={() => void mark(item)}>Marcar como leída</button>}
                  </div>
                </article>
              </li>)}
            </ul>}
            {(offset > 0 || page.data.hay_mas) && <nav className="accounts-pagination" aria-label="Páginas de notificaciones">
              <button type="button" className="secondary-button" disabled={offset === 0 || reading} onClick={() => {
                setOffset(offset - PAGE_SIZE)
                reload()
              }}>Anterior</button>
              <span>Página {offset / PAGE_SIZE + 1}</span>
              <button type="button" className="secondary-button" disabled={!page.data.hay_mas || reading} onClick={() => {
                setOffset(offset + PAGE_SIZE)
                reload()
              }}>Siguiente</button>
            </nav>}
          </>}
        </section>
      </main>
    </div>
  )
}
