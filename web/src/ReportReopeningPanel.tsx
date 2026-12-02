import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ReportRequestError, decideReopening, listReopenings, requestReopening } from './reportesApi'
import type { ReopeningDecision, ReopeningList } from './reportesApi'

const dateFmt = new Intl.DateTimeFormat('es-CO', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Bogota',
})
const stateLabels = {
  PENDIENTE: 'Pendiente',
  APROBADA: 'Aprobada',
  RECHAZADA: 'Rechazada',
}

type LoadState =
  | { kind: 'loading' }
  | { kind: 'ready'; data: ReopeningList }
  | { kind: 'blocked'; expired: boolean }
  | { kind: 'error' }
type Action =
  | { kind: 'request'; reason: string }
  | { kind: 'decision'; id: string; decision: ReopeningDecision; reason: string }

type Props = {
  reportId: string
  onChanged: (message: string) => Promise<void>
}

export default function ReportReopeningPanel({ reportId, onChanged }: Props) {
  const [page, setPage] = useState<LoadState>({ kind: 'loading' })
  const [refresh, setRefresh] = useState(0)
  const [reason, setReason] = useState('')
  const [decision, setDecision] = useState<ReopeningDecision>('APROBADA')
  const [reasonError, setReasonError] = useState('')
  const [error, setError] = useState('')
  const [confirmation, setConfirmation] = useState<Action | null>(null)
  const [busy, setBusy] = useState(false)
  const locked = useRef(false)
  const mounted = useRef(false)
  const reasonField = useRef<HTMLTextAreaElement>(null)
  const confirmationHeading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    listReopenings(reportId, controller.signal).then(data => {
      if (!controller.signal.aborted) setPage({ kind: 'ready', data })
    }).catch(err => {
      if (controller.signal.aborted) return
      if (err instanceof ReportRequestError && (err.status === 401 || err.status === 403)) {
        setPage({ kind: 'blocked', expired: err.status === 401 })
      } else {
        setPage({ kind: 'error' })
      }
    })
    return () => controller.abort()
  }, [refresh, reportId])

  useEffect(() => {
    if (confirmation) confirmationHeading.current?.focus()
  }, [confirmation])

  function reload() {
    setPage({ kind: 'loading' })
    setRefresh(value => value + 1)
  }

  function prepare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (locked.current || page.kind !== 'ready') return
    const text = reason.trim()
    if (!text || [...text].length > 1000) {
      setReasonError('Escribe un motivo de 1 a 1000 caracteres.')
      reasonField.current?.focus()
      return
    }
    setReasonError('')
    setError('')
    const pending = page.data.items.find(item => item.estado === 'PENDIENTE')
    if (page.data.puede_decidir && pending) {
      setConfirmation({ kind: 'decision', id: pending.id, decision, reason: text })
    } else if (page.data.puede_solicitar) {
      setConfirmation({ kind: 'request', reason: text })
    }
  }

  async function confirm() {
    if (!confirmation || locked.current) return
    locked.current = true
    setBusy(true)
    setError('')
    try {
      if (confirmation.kind === 'request') {
        await requestReopening(reportId, confirmation.reason)
      } else {
        await decideReopening(reportId, confirmation.id, confirmation.decision, confirmation.reason)
      }
      if (!mounted.current) return
      setConfirmation(null)
      setReason('')
      reload()
      await onChanged(confirmation.kind === 'request' ? 'Solicitud de reapertura registrada.' : confirmation.decision === 'APROBADA'
        ? 'Solicitud aprobada. El reporte volvió al estado clasificado.'
        : 'Solicitud rechazada. El reporte permanece cerrado.')
    } catch (err) {
      if (!mounted.current) return
      if (err instanceof ReportRequestError && err.status === 409) {
        setConfirmation(null)
        reload()
        setError('La solicitud o el estado del reporte cambió. Revisa la información actualizada.')
      } else if (err instanceof ReportRequestError && (err.status === 401 || err.status === 403)) {
        setConfirmation(null)
        setPage({ kind: 'blocked', expired: err.status === 401 })
      } else {
        setError('No pudimos confirmar la operación. Puedes reintentar con el mismo motivo.')
      }
    } finally {
      locked.current = false
      if (mounted.current) setBusy(false)
    }
  }

  const canRequest = page.kind === 'ready' && page.data.puede_solicitar
  const canDecide = page.kind === 'ready' && page.data.puede_decidir

  return (
    <section className="rep-reopening" aria-labelledby="rep-reopening-title">
      <h3 id="rep-reopening-title">Reapertura del reporte</h3>
      {error && <p className="accounts-error" role="alert">{error}</p>}
      {page.kind === 'loading' && <p role="status">Consultando solicitudes de reapertura…</p>}
      {page.kind === 'blocked' && <p role="alert">{page.expired
        ? 'Tu sesión ya no está disponible. Ingresa de nuevo para continuar.'
        : 'Tu sesión no tiene permiso para consultar la reapertura de este reporte.'}</p>}
      {page.kind === 'error' && <>
        <p role="alert">No pudimos consultar las solicitudes de reapertura.</p>
        <button type="button" className="secondary-button" onClick={reload}>Reintentar</button>
      </>}
      {page.kind === 'ready' && (page.data.items.length === 0
        ? <p>No hay solicitudes de reapertura registradas.</p>
        : <ul className="rep-reopening-list">{page.data.items.map(item => <li key={item.id}>
            <strong>{stateLabels[item.estado]}</strong> · <time dateTime={item.solicitada_en}>{dateFmt.format(new Date(item.solicitada_en))}</time>
            <p><strong>Motivo de la solicitud</strong> {item.motivo}</p>
            {item.decidida_en && <p><strong>Motivo de la decisión</strong> {item.motivo_decision} · <time dateTime={item.decidida_en}>{dateFmt.format(new Date(item.decidida_en))}</time></p>}
          </li>)}</ul>)}
      {confirmation ? <div className="rep-reopening-confirm">
        <h4 tabIndex={-1} ref={confirmationHeading}>{confirmation.kind === 'request'
          ? 'Confirmar solicitud de reapertura'
          : confirmation.decision === 'APROBADA' ? 'Confirmar aprobación' : 'Confirmar rechazo'}</h4>
        <p>{confirmation.kind === 'request'
          ? 'El reporte permanecerá cerrado hasta que un funcionario resuelva la solicitud.'
          : confirmation.decision === 'APROBADA' ? 'El reporte volverá a clasificado. Sus órdenes y evidencias se conservarán.' : 'El reporte permanecerá cerrado.'}</p>
        <p><strong>Motivo</strong> {confirmation.reason}</p>
        <div className="accounts-dialog-actions">
          <button type="button" className="secondary-button" disabled={busy} onClick={() => {
            setConfirmation(null)
            setError('')
            requestAnimationFrame(() => reasonField.current?.focus())
          }}>Volver</button>
          <button type="button" className="submit-button" disabled={busy} onClick={() => void confirm()}>{busy ? 'Guardando…' : 'Confirmar'}</button>
        </div>
      </div> : (canRequest || canDecide) && <form onSubmit={prepare} noValidate>
        {canDecide && <div className="field">
          <label htmlFor="rep-reopening-decision">Decisión</label>
          <select id="rep-reopening-decision" value={decision} onChange={event => {
            setDecision(event.target.value === 'RECHAZADA' ? 'RECHAZADA' : 'APROBADA')
          }}>
            <option value="APROBADA">Aprobar y reabrir</option>
            <option value="RECHAZADA">Rechazar solicitud</option>
          </select>
        </div>}
        <div className="field">
          <label htmlFor="rep-reopening-reason">{canDecide ? 'Motivo de la decisión' : 'Motivo para solicitar la reapertura'} <span aria-hidden="true">*</span></label>
          <textarea id="rep-reopening-reason" ref={reasonField} rows={3} required value={reason} onChange={event => {
            setReason(event.target.value)
            setReasonError('')
          }} aria-invalid={Boolean(reasonError)} aria-describedby={reasonError ? 'rep-reopening-reason-error' : undefined} />
          {reasonError && <p className="field-error" id="rep-reopening-reason-error" role="alert">{reasonError}</p>}
        </div>
        <button type="submit" className="submit-button">{canDecide ? 'Revisar decisión' : 'Solicitar reapertura'}</button>
      </form>}
    </section>
  )
}
