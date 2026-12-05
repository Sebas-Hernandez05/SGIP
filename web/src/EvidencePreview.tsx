import { useEffect, useState } from 'react'
import { fetchEvidenceBlobUrl } from './reportesApi'

type ImageState = { kind: 'loading' } | { kind: 'error' } | { kind: 'ready'; url: string }

export default function EvidencePreview({ reportId, evidenceId, nombre }: {
  reportId: string
  evidenceId: string
  nombre: string
}) {
  const [image, setImage] = useState<ImageState>({ kind: 'loading' })
  useEffect(() => {
    const controller = new AbortController()
    let url = ''
    void fetchEvidenceBlobUrl(reportId, evidenceId, controller.signal).then(created => {
      if (controller.signal.aborted) {
        URL.revokeObjectURL(created)
        return
      }
      url = created
      setImage({ kind: 'ready', url })
    }).catch(() => {
      if (!controller.signal.aborted) setImage({ kind: 'error' })
    })
    return () => {
      controller.abort()
      if (url) URL.revokeObjectURL(url)
    }
  }, [reportId, evidenceId])

  if (image.kind === 'error') return <p role="status">No fue posible cargar la fotografía ({nombre}).</p>
  if (image.kind === 'loading') return <p role="status">Cargando fotografía…</p>
  return <img className="rep-evidence-img" src={image.url} alt={'Evidencia: ' + nombre}
    onError={() => setImage({ kind: 'error' })} />
}
