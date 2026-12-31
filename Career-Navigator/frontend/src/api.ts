export interface ApiError extends Error { status?: number; detail?: any }
interface Options { method?: string; body?: unknown; form?: FormData }
// Thin fetch wrapper: cookies for sessions, readable errors, file downloads.
async function parse<T = any>(res: Response): Promise<T> {
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const d = data.detail
    const err: ApiError = new Error(typeof d === 'string' ? d : d?.message || (Array.isArray(d) ? d.map((x: any) => x.msg).join('; ') : 'Something went wrong'))
    err.status = res.status
    err.detail = typeof d === 'object' ? d : null
    throw err
  }
  return data
}

export async function api<T = any>(path: string, { method = 'GET', body, form }: Options = {}): Promise<T> {
  const opts: RequestInit & { headers: Record<string, string> } = { method, credentials: 'include', headers: {} }
  if (form) opts.body = form
  else if (body !== undefined) { opts.body = JSON.stringify(body); opts.headers['Content-Type'] = 'application/json' }
  let res
  try { res = await fetch('/api' + path, opts) } catch { throw new Error('Cannot reach the server. Check your connection and try again.') }
  return parse(res)
}
export const get = <T = any>(p: string) => api<T>(p)
export const post = <T = any>(p: string, body?: unknown) => api<T>(p, { method: 'POST', body: body ?? {} })
export const put = <T = any>(p: string, body?: unknown) => api<T>(p, { method: 'PUT', body })
export const patch = <T = any>(p: string, body?: unknown) => api<T>(p, { method: 'PATCH', body })
export const del = <T = any>(p: string, body?: unknown) => api<T>(p, { method: 'DELETE', body })

export async function download(path: string, body: unknown, fallbackName = 'download'): Promise<void> {
  const res = await fetch('/api' + path, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!res.ok) await parse(res)
  const blob = await res.blob()
  const cd = res.headers.get('Content-Disposition') || ''
  const name = /filename="?([^"]+)"?/.exec(cd)?.[1] || fallbackName
  const url = URL.createObjectURL(blob)
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}

export const ago = (iso?: string | null) => {
  if (!iso) return ''
  const s = (Date.now() - new Date(iso).getTime()) / 1000
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  if (s < 86400 * 7) return `${Math.floor(s / 86400)} d ago`
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}
export const money = (n?: number) => (n ? new Intl.NumberFormat('fr-FR').format(n) + ' XAF' : '')
export const initials = (name = ''): string => name.split(/\s+/).filter(Boolean).map((w, i, a) => (i === 0 || i === a.length - 1 ? w[0] : '')).join('').toUpperCase() || '?'
