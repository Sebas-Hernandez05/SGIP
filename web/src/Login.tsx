import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { requestSession, roleLabels, sessionDeadline } from './session'
import type { Session } from './session'

const expired = 'La sesión ya no está disponible. Ingresa de nuevo para continuar.'
const unavailable = 'El servicio no está disponible. Intenta más tarde.'
const channelDenied = 'Tu cuenta no tiene acceso desde este canal.'

type View =
  | { kind: 'checking' }
  | { kind: 'login'; notice?: string; retry?: boolean }
  | { kind: 'active'; session: Session }
  | { kind: 'closing' }
  | { kind: 'close-error' }

function LoginForm({ onSession }: { onSession: (session: Session) => void }) {
  const [correo, setCorreo] = useState('')
  const [contrasena, setContrasena] = useState('')
  const [passwordVisible, setPasswordVisible] = useState(false)
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const [errors, setErrors] = useState({ correo: '', contrasena: '' })
  const alert = useRef<HTMLDivElement>(null)
  const locked = useRef(false)

  function showError(text: string) {
    setMessage(text)
    requestAnimationFrame(() => alert.current?.focus())
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (locked.current) return
    const email = correo.trim().toLowerCase()
    const nextErrors = {
      correo: email.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ? '' : 'Escribe un correo electrónico válido.',
      contrasena: !contrasena || [...contrasena].length > 128 ? 'Revisa tu contraseña.' : '',
    }
    setErrors(nextErrors)
    if (nextErrors.correo || nextErrors.contrasena) {
      showError('Revisa los campos indicados para continuar.')
      return
    }

    locked.current = true
    setMessage('')
    setPending(true)
    try {
      const { status, session } = await requestSession({ method: 'POST', credentials: { correo: email, contrasena } })
      if (session) onSession(session)
      else if (status === 401) showError('El correo o la contraseña no son válidos.')
      else if (status === 403) showError(channelDenied)
      else if (status === 422) showError('Revisa el correo y la contraseña.')
      else showError(unavailable)
    } catch {
      showError('No pudimos confirmar el ingreso. Revisa tu conexión e intenta de nuevo.')
    } finally {
      setContrasena('')
      setPasswordVisible(false)
      setPending(false)
      locked.current = false
    }
  }

  return (
    <>
      {message && <div className="error-summary" ref={alert} role="alert" tabIndex={-1}><p>{message}</p></div>}
      <form onSubmit={submit} noValidate aria-busy={pending}>
        <fieldset disabled={pending}>
          <div className="field">
            <label htmlFor="login-correo">Correo electrónico <span aria-hidden="true">*</span></label>
            <input id="login-correo" type="email" name="correo" autoComplete="username" autoCapitalize="none" spellCheck={false} required value={correo} onChange={event => {
              setCorreo(event.target.value)
              setErrors(previous => ({ ...previous, correo: '' }))
            }} aria-invalid={Boolean(errors.correo)} aria-describedby={errors.correo ? 'login-correo-error' : undefined} />
            {errors.correo && <p id="login-correo-error" className="field-error">{errors.correo}</p>}
          </div>
          <div className="field">
            <label htmlFor="login-contrasena">Contraseña <span aria-hidden="true">*</span></label>
            <div className="password-row">
              <input id="login-contrasena" name="contrasena" type={passwordVisible ? 'text' : 'password'} autoComplete="current-password" autoCapitalize="none" spellCheck={false} required value={contrasena} onChange={event => {
                setContrasena(event.target.value)
                setErrors(previous => ({ ...previous, contrasena: '' }))
              }} aria-invalid={Boolean(errors.contrasena)} aria-describedby={errors.contrasena ? 'login-contrasena-error' : undefined} />
              <button type="button" className="password-toggle" aria-controls="login-contrasena" aria-label={passwordVisible ? 'Ocultar contraseña' : 'Mostrar contraseña'} aria-pressed={passwordVisible} onClick={() => setPasswordVisible(previous => !previous)}>{passwordVisible ? 'Ocultar' : 'Mostrar'}</button>
            </div>
            {errors.contrasena && <p id="login-contrasena-error" className="field-error">{errors.contrasena}</p>}
          </div>
          <button type="submit" className="submit-button">{pending ? 'Ingresando…' : 'Ingresar a SGIP'}</button>
        </fieldset>
        <p className="request-status" role="status">{pending ? 'Estamos verificando tu acceso.' : ''}</p>
      </form>
    </>
  )
}

export default function Login() {
  const [view, setView] = useState<View>({ kind: 'checking' })
  const [check, setCheck] = useState(0)
  const heading = useRef<HTMLHeadingElement>(null)
  const closing = useRef(false)
  const session = view.kind === 'active' ? view.session : null

  useEffect(() => {
    const controller = new AbortController()
    let current = true
    requestSession({ method: 'GET' }, controller).then(({ status, session }) => {
      if (!current) return
      if (session && sessionDeadline(session) > Date.now()) setView({ kind: 'active', session })
      else if (status === 403) setView({ kind: 'login', notice: channelDenied })
      else if (status === 401 || session) setView({ kind: 'login', notice: session ? expired : undefined })
      else setView({ kind: 'login', notice: 'No pudimos verificar tu sesión.', retry: true })
    }).catch(() => {
      if (current) setView({ kind: 'login', notice: 'No pudimos verificar tu sesión. Revisa tu conexión.', retry: true })
    })
    return () => {
      current = false
      controller.abort()
    }
  }, [check])

  useEffect(() => {
    if (!session) return
    const deadline = sessionDeadline(session)
    let timeout: number
    function checkDeadline() {
      window.clearTimeout(timeout)
      const remaining = deadline - Date.now()
      if (remaining <= 0) {
        setView(current => current.kind === 'active' && current.session === session ? { kind: 'login', notice: expired } : current)
      } else {
        timeout = window.setTimeout(checkDeadline, remaining)
      }
    }
    checkDeadline()
    document.addEventListener('visibilitychange', checkDeadline)
    window.addEventListener('focus', checkDeadline)
    return () => {
      window.clearTimeout(timeout)
      document.removeEventListener('visibilitychange', checkDeadline)
      window.removeEventListener('focus', checkDeadline)
    }
  }, [session])

  useEffect(() => {
    heading.current?.focus()
  }, [view.kind])

  function showSession(session: Session) {
    if (sessionDeadline(session) > Date.now()) setView({ kind: 'active', session })
    else setView({ kind: 'login', notice: expired })
  }

  async function closeSession() {
    if (closing.current) return
    closing.current = true
    setView({ kind: 'closing' })
    try {
      const { status } = await requestSession({ method: 'DELETE' })
      if (status === 204) setView({ kind: 'login', notice: 'Cerraste sesión.' })
      else if (status === 401) setView({ kind: 'login', notice: expired })
      else setView({ kind: 'close-error' })
    } catch {
      setView({ kind: 'close-error' })
    } finally {
      closing.current = false
    }
  }

  return (
    <section className="form-panel" aria-labelledby="login-title">
      {view.kind === 'active' ? <div className="success-panel">
        <p className="eyebrow">Sesión activa</p>
        <h2 id="login-title" ref={heading} tabIndex={-1}>Hola, {view.session.usuario.nombre}</h2>
        <p>{roleLabels[view.session.usuario.rol]} · {view.session.usuario.correo}</p>
        {view.session.usuario.rol === 'administrador' && <p><a href="?vista=cuentas">Administrar cuentas</a> · <a href="?vista=parametrizacion">Parametrización</a></p>}
        {view.session.usuario.rol === 'ciudadano' && <p><a href="?vista=reportes">Mis reportes urbanos</a></p>}
        {view.session.usuario.rol === 'funcionario' && <p>
          <a href="?vista=gestion-reportes">Gestionar reportes</a> · <a href="?vista=duplicados">Posibles duplicados</a>
        </p>}
        <p><a href="?vista=notificaciones">Notificaciones</a></p>
        <button className="secondary-button" type="button" onClick={() => void closeSession()}>Cerrar sesión</button>
      </div> : view.kind === 'closing' || view.kind === 'close-error' ? <>
        <h2 id="login-title" ref={heading} tabIndex={-1}>Cerrar sesión</h2>
        {view.kind === 'closing' ? <p role="status">Estamos cerrando tu sesión.</p> : <>
          <p className="error-summary" role="alert">No pudimos confirmar el cierre. Revisa tu conexión e intenta de nuevo.</p>
          <button className="secondary-button" type="button" onClick={() => void closeSession()}>Reintentar cierre</button>
        </>}
      </> : <>
        <p className="eyebrow">Bienvenido de nuevo</p>
        <h2 id="login-title" ref={heading} tabIndex={-1}>Tu ciudad te espera</h2>
        {view.kind === 'checking' ? <p role="status">Estamos comprobando si ya tienes una sesión.</p> : <>
          <p className="form-intro">Ingresa para continuar en SGIP.</p>
          {view.notice && <p role="status" className="form-intro">{view.notice}</p>}
          {view.retry && <button className="secondary-button auth-retry" type="button" onClick={() => {
            setView({ kind: 'checking' })
            setCheck(previous => previous + 1)
          }}>Volver a comprobar sesión</button>}
          <LoginForm onSession={showSession} />
        </>}
        <p className="auth-navigation"><a href="?vista=registro">Crear cuenta ciudadana</a></p>
      </>}
      <p className="demo-note">Entorno académico. Utiliza únicamente datos ficticios.</p>
    </section>
  )
}
