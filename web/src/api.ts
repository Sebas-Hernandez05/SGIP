export function apiUrl(path: string) {
  const configured = import.meta.env.VITE_API_URL?.trim()
  const base = configured || (import.meta.env.DEV
    ? 'http://localhost:8000'
    : (typeof window !== 'undefined' && window.location.protocol === 'https:' ? window.location.origin : ''))
  if (!base) throw new Error('configuration')
  const url = new URL(base)
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)
  if (url.username || url.password || url.search || url.hash ||
    (url.protocol !== 'https:' && !(import.meta.env.DEV && local && url.protocol === 'http:'))) throw new Error('configuration')
  return `${base.replace(/\/+$/, '')}${path}`
}
