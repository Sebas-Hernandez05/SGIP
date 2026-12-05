import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import {
  AccountsRequestError, accountsPageSize, changeAccountStatus, createAccount, editAccount, listAccounts,
} from './accountsApi'
import type { Account } from './accountsApi'
import { roleLabels } from './session'
import './Accounts.css'

type Action = { kind: 'create' } | { kind: 'edit' | 'status'; account: Account }
type AccountPage =
  | { kind: 'loading' }
  | { kind: 'ready'; data: Awaited<ReturnType<typeof listAccounts>> }
  | { kind: 'blocked'; status: 401 | 403 }
  | { kind: 'error' }

const loginHref = '?vista=ingresar'
const statusLabels = { activo: 'Activo', inactivo: 'Inactivo' }
const registrationFormat = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeZone: 'America/Bogota' })

function authStatus(error: unknown) {
  if (error instanceof AccountsRequestError && (error.status === 401 || error.status === 403)) return error.status
  return null
}

function saveError(error: unknown) {
  if (error instanceof AccountsRequestError) {
    if (error.status === 409) return 'El correo ya está registrado. Usa otro correo.'
    if (error.status === 422) return 'Revisa los datos de la cuenta e intenta de nuevo.'
    if (error.status === 404) return 'La cuenta ya no está disponible. Vuelve a cargar la lista.'
    if (error.status === 503) return 'El servicio no está disponible. Intenta más tarde.'
  }
  return 'No pudimos confirmar el cambio. Revisa tu conexión y comprueba la lista antes de reintentar.'
}

function AccountDialog({ title, busy, children, onClose }: {
  title: string; busy: boolean; children: ReactNode; onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const element = dialog.current
    if (!element) return
    const opener = document.activeElement
    element.showModal()
    return () => {
      element.close()
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus()
    }
  }, [])

  return (
    <dialog ref={dialog} className="accounts-dialog" aria-labelledby="accounts-dialog-title" onCancel={event => {
      event.preventDefault()
      if (!busy) onClose()
    }}>
      <h2 id="accounts-dialog-title">{title}</h2>
      {children}
    </dialog>
  )
}

function AccountEditor({ action, onClose, onSave, onBlocked }: {
  action: Action; onClose: () => void; onSave: (message: string) => void; onBlocked: (status: 401 | 403) => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const locked = useRef(false)
  const alert = useRef<HTMLParagraphElement>(null)
  const account = action.kind === 'create' ? null : action.account
  const activate = account?.estado === 'inactivo'
  const title = action.kind === 'create' ? 'Nueva cuenta'
    : action.kind === 'edit' ? 'Editar cuenta' : activate ? 'Activar cuenta' : 'Desactivar cuenta'

  function showError(message: string) {
    setError(message)
    requestAnimationFrame(() => alert.current?.focus())
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (locked.current) return
    const form = new FormData(event.currentTarget)
    const nombre = String(form.get('nombre') ?? '').trim()
    const correo = String(form.get('correo') ?? '').trim().toLowerCase()
    const contrasena = String(form.get('contrasena') ?? '')
    const rol = form.get('rol')
    if (action.kind !== 'status' && ([...nombre].length < 2 || [...nombre].length > 120)) {
      showError('Escribe un nombre de 2 a 120 caracteres.')
      return
    }
    if (action.kind === 'create' && ([...contrasena].length < 12 || [...contrasena].length > 128)) {
      showError('Usa una contraseña de 12 a 128 caracteres.')
      return
    }

    locked.current = true
    setBusy(true)
    setError('')
    try {
      if (action.kind === 'create') {
        if (rol !== 'funcionario' && rol !== 'cuadrilla') {
          showError('Selecciona el rol de la cuenta.')
          return
        }
        await createAccount({ nombre, correo, rol, contrasena })
        onSave('Cuenta creada.')
      } else if (action.kind === 'edit') {
        await editAccount(action.account.id, { nombre, correo })
        onSave('Cambios guardados.')
      } else {
        await changeAccountStatus(action.account.id, activate ? 'activo' : 'inactivo')
        onSave(activate ? 'Cuenta activada.' : 'Cuenta desactivada.')
      }
    } catch (failure) {
      const status = authStatus(failure)
      if (status) onBlocked(status)
      else showError(saveError(failure))
    } finally {
      locked.current = false
      setBusy(false)
    }
  }

  return (
    <AccountDialog title={title} busy={busy} onClose={onClose}>
      {error && <p className="error-summary" role="alert" ref={alert} tabIndex={-1}>{error}</p>}
      <form onSubmit={submit} aria-busy={busy}>
        <fieldset disabled={busy}>
          {action.kind === 'status' ? (
            <p>{activate ? 'La cuenta podrá iniciar sesión de nuevo.' : 'La cuenta quedará sin acceso y se revocará su sesión.'} <strong>{action.account.nombre}</strong> · {action.account.correo}</p>
          ) : <>
            <div className="field">
              <label htmlFor="account-name">Nombre completo</label>
              <input id="account-name" name="nombre" required defaultValue={account?.nombre ?? ''} autoComplete="off" />
            </div>
            <div className="field">
              <label htmlFor="account-email">Correo electrónico</label>
              <input id="account-email" name="correo" type="email" required maxLength={254} defaultValue={account?.correo ?? ''} autoComplete="off" />
            </div>
            {action.kind === 'create' && <>
              <div className="field">
                <label htmlFor="account-role">Rol</label>
                <select id="account-role" name="rol" defaultValue="funcionario">
                  <option value="funcionario">Funcionario</option>
                  <option value="cuadrilla">Cuadrilla</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="account-password">Contraseña inicial</label>
                <input id="account-password" name="contrasena" type="password" autoComplete="new-password" required aria-describedby="account-password-help" />
                <p id="account-password-help" className="field-help">Entre 12 y 128 caracteres.</p>
              </div>
            </>}
          </>}
          <div className="accounts-dialog-actions">
            <button type="button" className="secondary-button" onClick={onClose}>Cancelar</button>
            <button type="submit" className="submit-button">
              {busy ? 'Guardando…' : action.kind === 'edit' ? 'Guardar cambios' : action.kind === 'create' ? 'Crear cuenta' : title}
            </button>
          </div>
        </fieldset>
      </form>
    </AccountDialog>
  )
}

function AccountsTable({ accounts, onAction }: { accounts: Account[]; onAction: (action: Action) => void }) {
  return (
    <div className="accounts-table-scroll" role="region" aria-label="Tabla de cuentas" tabIndex={0}>
      <table>
        <thead><tr>
          <th scope="col">Nombre</th><th scope="col">Correo</th><th scope="col">Rol</th>
          <th scope="col">Estado</th><th scope="col">Registro</th><th scope="col">Acciones</th>
        </tr></thead>
        <tbody>
          {accounts.map(account => {
            const statusAction = account.estado === 'activo' ? 'Desactivar' : 'Activar'
            return (
              <tr key={account.id}>
                <th scope="row">{account.nombre}</th>
                <td>{account.correo}</td>
                <td>{roleLabels[account.rol]}</td>
                <td><span className={`accounts-status accounts-status-${account.estado}`}>{statusLabels[account.estado]}</span></td>
                <td><time dateTime={account.fecha_registro}>{registrationFormat.format(new Date(account.fecha_registro))}</time></td>
                <td><div className="accounts-row-actions">
                  <button className="secondary-button" type="button" aria-label={`Editar ${account.nombre}`} onClick={() => onAction({ kind: 'edit', account })}>Editar</button>
                  <button className="secondary-button" type="button" aria-label={`${statusAction} ${account.nombre}`} onClick={() => onAction({ kind: 'status', account })}>{statusAction}</button>
                </div></td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export default function Accounts() {
  const [page, setPage] = useState<AccountPage>({ kind: 'loading' })
  const [offset, setOffset] = useState(0)
  const [revision, setRevision] = useState(0)
  const [action, setAction] = useState<Action | null>(null)
  const [notice, setNotice] = useState('')
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    let current = true
    listAccounts(offset, controller).then(data => {
      if (current) setPage({ kind: 'ready', data })
    }).catch(error => {
      if (!current) return
      const status = authStatus(error)
      setPage(status ? { kind: 'blocked', status } : { kind: 'error' })
    })
    return () => {
      current = false
      controller.abort()
    }
  }, [offset, revision])

  useEffect(() => {
    const previousTitle = document.title
    document.title = 'Gestión de cuentas | SGIP Pereira'
    heading.current?.focus()
    return () => { document.title = previousTitle }
  }, [])

  useEffect(() => {
    function refreshAfterBack(event: PageTransitionEvent) {
      if (!event.persisted) return
      setAction(null)
      setNotice('')
      setPage({ kind: 'loading' })
      setRevision(previous => previous + 1)
    }
    window.addEventListener('pageshow', refreshAfterBack)
    return () => window.removeEventListener('pageshow', refreshAfterBack)
  }, [])

  function reload(nextOffset = offset) {
    setPage({ kind: 'loading' })
    if (nextOffset === offset) setRevision(previous => previous + 1)
    else setOffset(nextOffset)
  }

  function saved(message: string) {
    setAction(null)
    setNotice(message)
    reload(action?.kind === 'create' ? 0 : offset)
    requestAnimationFrame(() => heading.current?.focus())
  }

  function blocked(status: 401 | 403) {
    setAction(null)
    setNotice('')
    setPage({ kind: 'blocked', status })
    requestAnimationFrame(() => heading.current?.focus())
  }

  const ready = page.kind === 'ready'
  return (
    <div className="accounts-shell">
      <a className="skip-link" href="#contenido">Ir al contenido</a>
      <aside className="accounts-sidebar">
        <a className="brand" href="/" aria-label="SGIP, inicio"><span className="logo" aria-hidden="true">↗</span> SGIP</a>
        <nav aria-label="Administración">
          <a className="accounts-current" href="?vista=cuentas" aria-current="page">Cuentas</a>
          <a className="accounts-profile" style={{ marginTop: 6 }} href="?vista=parametrizacion">Parametrización</a>
        </nav>
        <a className="accounts-profile" href={loginHref}>Mi sesión</a>
      </aside>
      <main id="contenido" className="accounts-content">
        <p className="eyebrow">Administración</p>
        <div className="accounts-heading">
          <h1 ref={heading} tabIndex={-1}>Gestión de cuentas</h1>
          {ready && <button className="submit-button" type="button" onClick={() => setAction({ kind: 'create' })}>Nueva cuenta</button>}
        </div>
        <p className="accounts-notice" role="status">{notice}</p>
        <section className="accounts-card" aria-label="Cuentas administrables">
          {page.kind === 'loading' && <p className="accounts-message" role="status">Cargando cuentas…</p>}
          {page.kind === 'blocked' && <div className="accounts-message">
            <p role="alert">{page.status === 401 ? 'Tu sesión ya no está disponible. Ingresa de nuevo para continuar.'
              : 'Tu cuenta no tiene permiso para administrar cuentas desde este canal.'}</p>
            <a href={loginHref}>{page.status === 401 ? 'Iniciar sesión' : 'Volver a mi sesión'}</a>
          </div>}
          {page.kind === 'error' && <div className="accounts-message">
            <p role="alert">No pudimos cargar las cuentas. Revisa tu conexión e intenta de nuevo.</p>
            <button className="secondary-button" type="button" onClick={() => reload()}>Volver a cargar</button>
          </div>}
          {page.kind === 'ready' && <>
            {page.data.cuentas.length > 0
              ? <AccountsTable accounts={page.data.cuentas} onAction={setAction} />
              : <p className="accounts-message" role="status">{offset ? 'No hay cuentas en esta página.' : 'Aún no hay cuentas para administrar.'}</p>}
            {(offset > 0 || page.data.hay_mas) && <nav className="accounts-pagination" aria-label="Páginas de cuentas">
              <button type="button" className="secondary-button" disabled={offset === 0}
                onClick={() => { reload(Math.max(0, offset - accountsPageSize)); heading.current?.focus() }}>Anterior</button>
              <span aria-live="polite">Página {Math.floor(offset / accountsPageSize) + 1}</span>
              <button type="button" className="secondary-button" disabled={!page.data.hay_mas}
                onClick={() => { reload(offset + accountsPageSize); heading.current?.focus() }}>Siguiente</button>
            </nav>}
          </>}
        </section>
        {action && <AccountEditor action={action} onClose={() => setAction(null)} onSave={saved} onBlocked={blocked} />}
      </main>
    </div>
  )
}
