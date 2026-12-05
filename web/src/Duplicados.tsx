import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  DuplicateRequestError, duplicatePageSize, getDuplicate, listDuplicates, reviewDuplicate,
} from './duplicadosApi'
import type { DuplicateDetail, DuplicatePage, DuplicateReport, DuplicateStatus } from './duplicadosApi'
import EvidencePreview from './EvidencePreview'
import './Accounts.css'
import './Reportes.css'
import './Duplicados.css'

type View<T> = { kind: 'loading' | 'error' } | { kind: 'ready'; data: T }
type Decision = Exclude<DuplicateStatus, 'pendiente'>

const date = new Intl.DateTimeFormat('es-CO', {
  dateStyle: 'medium', timeStyle: 'medium', timeZone: 'America/Bogota',
})
const seconds = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 6 })
const states: Record<DuplicateStatus, string> = {
  pendiente: 'Pendiente', confirmada: 'Confirmada', descartada: 'Descartada',
}

function accessError(error: unknown) {
  if (error instanceof DuplicateRequestError && (error.status === 401 || error.status === 403)) return error.status
  return null
}

function ReportCard({ report, original }: { report: DuplicateReport; original: boolean }) {
  const photos = report.evidencias.filter(item => item.mime_type.startsWith('image/'))
  return (
    <article className="accounts-card dup-report">
      <span className="eyebrow">{original ? 'Posible reporte original' : 'Reporte evaluado'}</span>
      <h3>{report.codigo}</h3>
      <dl className="dup-description">
        <dt>Ubicación</dt><dd>{report.ubicacion_texto}</dd>
        {report.latitud != null && report.longitud != null && (
          <><dt>Coordenadas</dt><dd>{report.latitud}, {report.longitud}</dd></>
        )}
        <dt>Categoría</dt><dd>{report.categoria_nombre ?? 'Sin categoría'}</dd>
        <dt>Zona</dt><dd>{report.zona_nombre ?? 'Sin zona'}</dd>
        <dt>Fecha de registro</dt><dd><time dateTime={report.creado_en}>{date.format(new Date(report.creado_en))}</time></dd>
        <dt>Descripción</dt><dd>{report.descripcion || 'Sin descripción'}</dd>
      </dl>
      <h4>Fotografías</h4>
      {photos.length > 0 ? photos.map(item => (
        <EvidencePreview key={item.id} reportId={report.id} evidenceId={item.id} nombre={item.nombre_archivo} />
      )) : <p className="dup-empty-photos">Sin fotografías disponibles.</p>}
    </article>
  )
}

function DecisionForm({ onDecide }: { onDecide: (decision: Decision, reason: string) => Promise<string | undefined> }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const reasonInput = useRef<HTMLTextAreaElement>(null)
  const pending = useRef(false)
  const [decision, setDecision] = useState<Decision>('confirmada')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [reasonError, setReasonError] = useState('')
  const [saveError, setSaveError] = useState('')

  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const source = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null
    const length = [...reason.trim()].length
    if (!length || length > 1000) {
      setReasonError('Escribe un motivo de 1 a 1000 caracteres.')
      reasonInput.current?.focus()
      return
    }
    setDecision(source?.value === 'descartada' ? 'descartada' : 'confirmada')
    setSaveError('')
    dialog.current?.showModal()
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current) return
    pending.current = true
    setBusy(true)
    setSaveError('')
    try {
      const error = await onDecide(decision, reason.trim())
      if (error) setSaveError(error)
      else dialog.current?.close()
    } finally {
      pending.current = false
      setBusy(false)
    }
  }

  return (
    <>
      <form noValidate onSubmit={ask}>
        <div className="field">
          <label htmlFor="dup-reason">Motivo de la decisión</label>
          <textarea id="dup-reason" ref={reasonInput} required rows={3}
            placeholder="Describe qué verificaste" value={reason}
            aria-invalid={Boolean(reasonError)} aria-describedby={reasonError ? 'dup-reason-error' : undefined}
            onChange={e => { setReason(e.target.value); setReasonError('') }} />
          {reasonError && <p id="dup-reason-error" className="field-error" role="alert">{reasonError}</p>}
        </div>
        <div className="dup-actions">
          <button type="submit" value="confirmada" className="submit-button">Confirmar duplicado</button>
          <button type="submit" value="descartada" className="secondary-button">Descartar coincidencia</button>
        </div>
      </form>
      <dialog className="accounts-dialog" ref={dialog} aria-labelledby="dup-dialog-title"
        onCancel={event => { if (pending.current) event.preventDefault() }}>
        <h3 id="dup-dialog-title">Confirmar decisión</h3>
        <p>{decision === 'confirmada' ? '¿Confirmar que los reportes corresponden al mismo incidente?' : '¿Descartar la coincidencia entre estos reportes?'}</p>
        {saveError && <p className="error-summary" role="alert">{saveError}</p>}
        <form className="dup-actions" onSubmit={event => void save(event)}>
          <button type="button" className="secondary-button" disabled={busy} onClick={() => dialog.current?.close()}>Cancelar</button>
          <button type="submit" className="submit-button" disabled={busy}>{busy ? 'Registrando…' : 'Registrar decisión'}</button>
        </form>
      </dialog>
    </>
  )
}

export default function Duplicados() {
  const [status, setStatus] = useState<DuplicateStatus>('pendiente')
  const [offset, setOffset] = useState(0)
  const [list, setList] = useState<View<DuplicatePage>>({ kind: 'loading' })
  const [listVersion, setListVersion] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  const [detail, setDetail] = useState<View<DuplicateDetail>>({ kind: 'loading' })
  const [detailVersion, setDetailVersion] = useState(0)
  const [blocked, setBlocked] = useState<401 | 403 | null>(null)
  const [notice, setNotice] = useState('')
  const comparison = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    if (blocked) return
    const controller = new AbortController()
    void listDuplicates(status, offset, controller.signal).then(data => {
      if (!controller.signal.aborted) setList({ kind: 'ready', data })
    }).catch(error => {
      if (controller.signal.aborted) return
      const denied = accessError(error)
      if (denied) setBlocked(denied)
      setList({ kind: 'error' })
    })
    return () => controller.abort()
  }, [status, offset, listVersion, blocked])

  useEffect(() => {
    if (!selected || blocked) return
    const controller = new AbortController()
    void getDuplicate(selected, controller.signal).then(data => {
      if (controller.signal.aborted) return
      setDetail({ kind: 'ready', data })
      requestAnimationFrame(() => { if (!controller.signal.aborted) comparison.current?.focus() })
    }).catch(error => {
      if (controller.signal.aborted) return
      const denied = accessError(error)
      if (denied) setBlocked(denied)
      setDetail({ kind: 'error' })
    })
    return () => controller.abort()
  }, [selected, detailVersion, blocked])

  function refreshList() {
    setList({ kind: 'loading' })
    setListVersion(version => version + 1)
  }

  function refreshDetail() {
    setDetail({ kind: 'loading' })
    setDetailVersion(version => version + 1)
  }

  function changePage(next: number) {
    setSelected(null)
    setNotice('')
    setList({ kind: 'loading' })
    setOffset(next)
  }

  function changeStatus(next: DuplicateStatus) {
    setStatus(next)
    changePage(0)
  }

  async function decide(decision: Decision, reason: string) {
    if (!selected) return
    try {
      const data = await reviewDuplicate(selected, decision, reason)
      setNotice(decision === 'confirmada' ? 'Duplicidad confirmada.' : 'Coincidencia descartada.')
      setDetail({ kind: 'ready', data })
      refreshList()
      requestAnimationFrame(() => comparison.current?.focus())
    } catch (error) {
      const denied = accessError(error)
      if (denied) {
        setBlocked(denied)
      } else if (error instanceof DuplicateRequestError && error.status === 409) {
        setNotice('El candidato cambió. Revisa su estado actual antes de continuar.')
        refreshList()
        refreshDetail()
      } else if (error instanceof DuplicateRequestError && error.status === 422) {
        return 'Revisa el motivo antes de volver a registrar la decisión.'
      } else {
        return 'No se pudo registrar la decisión. Intenta de nuevo.'
      }
    }
  }

  const candidate = detail.kind === 'ready' ? detail.data : null

  return (
    <div className="accounts-shell">
      <a className="skip-link" href="#contenido">Ir al contenido</a>
      <aside className="accounts-sidebar">
        <a className="brand" href="/" aria-label="SGIP, inicio"><span className="logo" aria-hidden="true">↗</span> SGIP</a>
        <nav aria-label="Gestión de reportes" className="dup-nav">
          <a className="accounts-profile" href="?vista=gestion-reportes">Gestión de reportes</a>
          <a className="accounts-profile" href="?vista=ia">Clasificación IA</a>
          <a className="accounts-current" href="?vista=duplicados" aria-current="page">Posibles duplicados</a>
          <a className="accounts-profile" href="?vista=ordenes">Órdenes de trabajo</a>
          <a className="accounts-profile" href="?vista=indicadores">Indicadores</a>
        </nav>
        <a className="accounts-profile" href="?vista=ingresar">Mi sesión</a>
      </aside>
      <main id="contenido" className="accounts-content dup-content">
        <p className="eyebrow">Control de duplicados</p>
        <h1>Compara antes de decidir</h1>
        <p className="dup-intro">Revisa las coincidencias entre reportes antes de confirmar o descartar una duplicidad.</p>
        {blocked ? (
          <div className="accounts-card accounts-message">
            <p role="alert">{blocked === 401 ? 'Inicia sesión para continuar.' : 'Tu cuenta no tiene permiso para revisar duplicados.'}</p>
            <a href="?vista=ingresar">Volver a mi sesión</a>
          </div>
        ) : (
          <>
            <section className="accounts-card dup-inbox" aria-labelledby="dup-inbox-title">
              <div className="dup-inbox-heading">
                <h2 id="dup-inbox-title">Bandeja de posibles duplicados</h2>
                <div className="field dup-filter">
                  <label htmlFor="dup-status">Estado de revisión</label>
                  <select id="dup-status" value={status} onChange={e => changeStatus(e.target.value as DuplicateStatus)}>
                    <option value="pendiente">Pendientes</option>
                    <option value="confirmada">Confirmados</option>
                    <option value="descartada">Descartados</option>
                  </select>
                </div>
              </div>
              {list.kind === 'loading' && <p className="accounts-message" role="status">Cargando candidatos…</p>}
              {list.kind === 'error' && (
                <div className="accounts-message">
                  <p role="alert">No pudimos cargar la bandeja.</p>
                  <button type="button" className="secondary-button" onClick={refreshList}>Reintentar carga</button>
                </div>
              )}
              {list.kind === 'ready' && (
                <>
                  {list.data.items.length === 0 ? <p className="accounts-message" role="status">No hay candidatos en esta vista.</p> : (
                    <ul className="dup-rows">
                      {list.data.items.map(item => (
                        <li key={item.id} className="dup-row">
                          <div>
                            <strong>{item.reporte.codigo} · {item.reporte_original.codigo}</strong>
                            <span>{seconds.format(item.diferencia_segundos)} s de diferencia · {states[item.estado_revision]}</span>
                          </div>
                          <button type="button" className="secondary-button" aria-label={'Comparar ' + item.reporte.codigo + ' con ' + item.reporte_original.codigo}
                            onClick={() => {
                              if (selected === item.id) { if (detail.kind === 'error') refreshDetail(); else comparison.current?.focus(); return }
                              setNotice('')
                              setDetail({ kind: 'loading' })
                              setSelected(item.id)
                            }}>Comparar</button>
                        </li>
                      ))}
                    </ul>
                  )}
                  {(offset > 0 || list.data.hay_mas) && (
                    <div className="accounts-pagination" aria-label="Páginas de candidatos">
                      <button type="button" className="secondary-button" disabled={!offset} onClick={() => changePage(offset - duplicatePageSize)}>Anterior</button>
                      <button type="button" className="secondary-button" disabled={!list.data.hay_mas} onClick={() => changePage(offset + duplicatePageSize)}>Siguiente</button>
                    </div>
                  )}
                </>
              )}
            </section>
            <p className="accounts-notice" role="status">{notice}</p>
            {selected && (
              <section className="dup-comparison" aria-labelledby="dup-comparison-title">
                <h2 id="dup-comparison-title" ref={comparison} tabIndex={-1}>Comparación de reportes</h2>
                {detail.kind === 'loading' && <p role="status">Cargando comparación…</p>}
                {detail.kind === 'error' && (
                  <div className="accounts-card accounts-message">
                    <p role="alert">No pudimos cargar la comparación.</p>
                    <button type="button" className="secondary-button" onClick={refreshDetail}>Reintentar comparación</button>
                  </div>
                )}
                {candidate && (
                  <>
                    <div className="dup-pair">
                      <ReportCard report={candidate.reporte} original={false} />
                      <ReportCard report={candidate.reporte_original} original />
                    </div>
                    <section className="accounts-card dup-decision" aria-labelledby="dup-decision-title">
                      <h3 id="dup-decision-title">Coincidencias en texto</h3>
                      <dl className="dup-metrics">
                        <div><dt>Diferencia de tiempo</dt><dd>{seconds.format(candidate.diferencia_segundos)} s</dd></div>
                        <div><dt>Criterios al detectar</dt><dd>Mismo ciudadano, categoría y zona</dd></div>
                        <div><dt>Estado de revisión</dt><dd>{candidate.vigente ? states[candidate.estado_revision] : 'Fuera de la regla vigente'}</dd></div>
                      </dl>
                      {candidate.revision ? (
                        <dl className="dup-description">
                          <dt>Funcionario</dt><dd>{candidate.revision.funcionario_nombre}</dd>
                          <dt>Fecha de revisión</dt><dd><time dateTime={candidate.revision.fecha}>{date.format(new Date(candidate.revision.fecha))}</time></dd>
                          <dt>Motivo de la decisión</dt><dd>{candidate.revision.justificacion}</dd>
                        </dl>
                      ) : candidate.vigente && candidate.estado_revision === 'pendiente' && (
                        <DecisionForm key={candidate.id} onDecide={decide} />
                      )}
                    </section>
                  </>
                )}
              </section>
            )}
          </>
        )}
      </main>
    </div>
  )
}
