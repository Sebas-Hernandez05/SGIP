import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  ReportRequestError, answerInformationRequest, confirmReportAttention, getReportFollowup,
  sendInformationRequest, validateReportAttention,
} from './reportesApi'
import type { ReportFollowup } from './reportesApi'

const dateFmt = new Intl.DateTimeFormat('es-CO', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Bogota',
})

type Action =
  | { kind: 'solicitar' | 'responder'; id: string; text: string }
  | { kind: 'resolver' | 'cerrar' }
  | { kind: 'valorar'; satisfactory: boolean; comment: string | null }
type Page =
  | { kind: 'loading' }
  | { kind: 'ready'; data: ReportFollowup }
  | { kind: 'error'; message: string; retry: boolean }
type Props = {
  reportId: string
  mode: 'ciudadano' | 'funcionario'
  onChanged: (message: string) => Promise<void>
}

const confirmations: Record<Action['kind'], { title: string; description: string; notice: string }> = {
  solicitar: {
    title: 'Confirmar solicitud de información',
    description: 'El propietario recibirá la solicitud en sus notificaciones internas.',
    notice: 'Solicitud de información enviada.',
  },
  responder: {
    title: 'Confirmar respuesta',
    description: 'Se guardará una sola respuesta para esta solicitud.',
    notice: 'Respuesta registrada.',
  },
  resolver: {
    title: 'Confirmar resolución del reporte',
    description: 'Confirma que verificaste la atención. El estado cambiará a resuelto y el reporte seguirá disponible para la confirmación de cierre.',
    notice: 'Resolución confirmada. El reporte está resuelto.',
  },
  cerrar: {
    title: 'Confirmar cierre del reporte',
    description: 'Confirma que verificaste el cierre del caso. Se conservarán el historial, las órdenes y las evidencias.',
    notice: 'Cierre confirmado. El propietario recibirá una notificación.',
  },
  valorar: {
    title: 'Confirmar valoración ciudadana',
    description: 'La valoración se registrará en el historial del reporte. El estado del reporte se mantiene.',
    notice: 'Valoración registrada.',
  },
}

function queryError(err: unknown): Page {
  if (err instanceof ReportRequestError && (err.status === 401 || err.status === 403)) {
    return {
      kind: 'error',
      message: err.status === 401 ? 'Ingresa de nuevo para acceder a este seguimiento.' : 'Tu sesión no tiene permiso para consultar este seguimiento.',
      retry: false,
    }
  }
  return { kind: 'error', message: 'No pudimos consultar el seguimiento del reporte.', retry: true }
}

export default function ReportFollowupPanel({ reportId, mode, onChanged }: Props) {
  const [page, setPage] = useState<Page>({ kind: 'loading' })
  const [refresh, setRefresh] = useState(0)
  const [action, setAction] = useState<Action | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const latestRequest = useRef<{ id: string; text: string } | null>(null)
  const submitting = useRef(false)
  const mounted = useRef(false)
  const confirmHeading = useRef<HTMLHeadingElement>(null)
  const previousFocus = useRef<HTMLElement | null>(null)

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    getReportFollowup(reportId, controller.signal).then(data => {
      if (!controller.signal.aborted) setPage({ kind: 'ready', data })
    }).catch(err => {
      if (!controller.signal.aborted) setPage(queryError(err))
    })
    return () => controller.abort()
  }, [reportId, refresh])

  useEffect(() => {
    if (action) confirmHeading.current?.focus()
  }, [action])

  function reload() {
    setPage({ kind: 'loading' })
    setRefresh(value => value + 1)
  }

  function prepare(next: Action) {
    previousFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setError('')
    setAction(next)
  }

  function readForm(event: FormEvent<HTMLFormElement>, key: 'texto' | 'comentario') {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    const text = String(fields.get(key) ?? '').trim()
    if ((key === 'texto' && !text) || [...text].length > 1000) {
      setError(key === 'texto' ? 'Escribe un texto de 1 a 1000 caracteres.' : 'El comentario admite hasta 1000 caracteres.')
      form.querySelector('textarea')?.focus()
      return null
    }
    return { fields, text }
  }

  function prepareQuestion(event: FormEvent<HTMLFormElement>) {
    const input = readForm(event, 'texto')
    if (!input) return
    if (latestRequest.current?.text !== input.text) {
      latestRequest.current = { id: crypto.randomUUID(), text: input.text }
    }
    prepare({ kind: 'solicitar', ...latestRequest.current })
  }

  async function confirm() {
    if (!action || submitting.current) return
    submitting.current = true
    setBusy(true)
    setError('')
    try {
      switch (action.kind) {
        case 'solicitar':
          await sendInformationRequest(reportId, action.id, action.text)
          break
        case 'responder':
          await answerInformationRequest(reportId, action.id, action.text)
          break
        case 'resolver':
        case 'cerrar':
          await confirmReportAttention(reportId, action.kind)
          break
        case 'valorar':
          await validateReportAttention(reportId, action.satisfactory, action.comment)
      }
      if (!mounted.current) return
      setAction(null)
      await onChanged(confirmations[action.kind].notice)
    } catch (err) {
      if (!mounted.current) return
      if (err instanceof ReportRequestError && err.status === 409) {
        setAction(null)
        setError('Los datos o el estado del reporte cambiaron. Revisa la información actualizada.')
        reload()
      } else if (err instanceof ReportRequestError && (err.status === 401 || err.status === 403)) {
        setAction(null)
        setPage(queryError(err))
      } else {
        setError('No pudimos confirmar la operación. Intenta de nuevo.')
      }
    } finally {
      submitting.current = false
      if (mounted.current) setBusy(false)
    }
  }

  const citizen = mode === 'ciudadano'

  return <section className="rep-followup" aria-labelledby="rep-followup-title">
    <h3 id="rep-followup-title">Seguimiento y atención</h3>
    {error && <p className="accounts-error" role="alert">{error}</p>}
    {page.kind === 'loading' && <p role="status">Cargando seguimiento…</p>}
    {page.kind === 'error' && <>
      <p role="alert">{page.message}</p>
      {page.retry && <button type="button" className="secondary-button" onClick={reload}>Reintentar</button>}
    </>}
    {page.kind === 'ready' && <>
      <div hidden={action !== null}>
        <h4>Solicitudes de información</h4>
        {page.data.solicitudes_informacion.length === 0 && <p>No hay solicitudes de información.</p>}
        {page.data.solicitudes_informacion.length > 0 && <ul className="rep-reopening-list">
          {page.data.solicitudes_informacion.map(item => <li key={item.id}>
            <strong>{item.respuesta === null ? 'Pendiente de respuesta' : 'Respondida'}</strong>
            {' · '}<time dateTime={item.solicitada_en}>{dateFmt.format(new Date(item.solicitada_en))}</time>
            <p>{item.texto}</p>
            {item.respuesta !== null && <p><strong>Respuesta</strong> {item.respuesta}
              {item.respondida_en && <> · <time dateTime={item.respondida_en}>{dateFmt.format(new Date(item.respondida_en))}</time></>}
            </p>}
            {citizen && item.respuesta === null && <form noValidate onSubmit={event => {
              const input = readForm(event, 'texto')
              if (input) prepare({ kind: 'responder', id: item.id, text: input.text })
            }}>
              <div className="field">
                <label htmlFor={`rep-answer-${item.id}`}>Respuesta a la solicitud <span aria-hidden="true">*</span></label>
                <textarea id={`rep-answer-${item.id}`} name="texto" required rows={3} />
              </div>
              <button type="submit" className="secondary-button">Revisar respuesta</button>
            </form>}
          </li>)}
        </ul>}
        {page.data.puede_solicitar_informacion && <form onSubmit={prepareQuestion} noValidate>
          <div className="field">
            <label htmlFor="rep-question">Información que necesita el funcionario <span aria-hidden="true">*</span></label>
            <textarea id="rep-question" name="texto" rows={3} required />
          </div>
          <button type="submit" className="secondary-button">Solicitar información</button>
        </form>}

        {!citizen && <div className="rep-followup-workflow">
          <h4>Resolución y cierre</h4>
          {page.data.ordenes_pendientes > 0 && <p>
            {page.data.ordenes_pendientes === 1
              ? 'Hay una orden de trabajo pendiente.'
              : `Hay ${page.data.ordenes_pendientes} órdenes de trabajo pendientes.`}
            {' Todas las órdenes deben estar finalizadas o canceladas para verificar la resolución o el cierre.'}
          </p>}
          <div className="accounts-dialog-actions">
            {page.data.puede_confirmar_resolucion && <button type="button" className="secondary-button" onClick={() => prepare({ kind: 'resolver' })}>Verificar resolución</button>}
            {page.data.puede_cerrar && <button type="button" className="secondary-button" onClick={() => prepare({ kind: 'cerrar' })}>Verificar cierre</button>}
          </div>
        </div>}

        {(citizen || page.data.validacion) && <div className="rep-followup-workflow">
          <h4>Validación ciudadana</h4>
          {page.data.validacion ? <>
            <p><strong>{page.data.validacion.satisfactoria ? 'Satisfactoria' : 'Insatisfactoria'}</strong>
              {' · '}<time dateTime={page.data.validacion.creada_en}>{dateFmt.format(new Date(page.data.validacion.creada_en))}</time></p>
            {page.data.validacion.comentario && <p className="rep-followup-comment">{page.data.validacion.comentario}</p>}
          </> : page.data.puede_valorar ? <form noValidate onSubmit={event => {
            const input = readForm(event, 'comentario')
            if (!input) return
            const choice = input.fields.get('satisfactoria')
            if (choice !== 'si' && choice !== 'no') {
              setError('Selecciona una valoración para continuar.')
              event.currentTarget.querySelector('select')?.focus()
              return
            }
            prepare({ kind: 'valorar', satisfactory: choice === 'si', comment: input.text || null })
          }}>
            <div className="field">
              <label htmlFor="rep-satisfaction">Valoración de la atención <span aria-hidden="true">*</span></label>
              <select id="rep-satisfaction" name="satisfactoria" required defaultValue="">
                <option value="" disabled>Selecciona una valoración</option>
                <option value="si">Satisfactoria</option>
                <option value="no">Insatisfactoria</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="rep-validation-comment">Comentario opcional</label>
              <textarea id="rep-validation-comment" name="comentario" rows={3} />
            </div>
            <button type="submit" className="secondary-button">Revisar valoración</button>
          </form> : <p>La valoración se habilita al cerrar el reporte.</p>}
        </div>}
      </div>
      {action && <div className="rep-reopening-confirm" aria-busy={busy}>
        <h4 ref={confirmHeading} tabIndex={-1}>{confirmations[action.kind].title}</h4>
        <p>{confirmations[action.kind].description}</p>
        {'text' in action && <p>{action.text}</p>}
        {action.kind === 'valorar' && <>
          <p><strong>{action.satisfactory ? 'Satisfactoria' : 'Insatisfactoria'}</strong></p>
          {action.comment && <p>{action.comment}</p>}
        </>}
        <div className="accounts-dialog-actions">
          <button type="button" className="secondary-button" disabled={busy} onClick={() => {
            setAction(null)
            setError('')
            requestAnimationFrame(() => previousFocus.current?.focus())
          }}>Volver</button>
          <button type="button" className="submit-button" disabled={busy} onClick={() => void confirm()}>{busy ? 'Guardando…' : 'Confirmar'}</button>
        </div>
      </div>}
    </>}
  </section>
}
