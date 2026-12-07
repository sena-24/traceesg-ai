import { useCallback, useEffect, useState } from 'react'

export const getToken = () => localStorage.getItem('token') || ''
export const setSession = (token: string, user: any) => { localStorage.setItem('token', token); localStorage.setItem('user', JSON.stringify(user)) }
export const clearSession = () => { localStorage.removeItem('token'); localStorage.removeItem('user') }
export const getUser = () => { try { return JSON.parse(localStorage.getItem('user') || 'null') } catch { return null } }

export async function api<T = any>(path: string, opts: { method?: string; body?: any; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const t = getToken()
  if (t) headers.Authorization = `Bearer ${t}`
  if (opts.body) headers['Content-Type'] = 'application/json'
  let res: Response
  try {
    res = await fetch('/api' + path, { method: opts.method || (opts.body || opts.form ? 'POST' : 'GET'), headers, body: opts.form || (opts.body ? JSON.stringify(opts.body) : undefined) })
  } catch { throw new Error('Cannot reach the server. Is the backend running?') }
  if (res.status === 401 && !path.startsWith('/auth/')) { clearSession(); window.location.href = '/login'; throw new Error('Session expired') }
  if (!res.ok) {
    let msg = res.statusText
    try { const j = await res.json(); msg = typeof j.detail === 'string' ? j.detail : Array.isArray(j.detail) ? j.detail.map((d: any) => d.msg).join('; ') : msg } catch { /* ignore */ }
    throw new Error(msg)
  }
  return res.json()
}

export function useApi<T = any>(path: string | null, deps: any[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const load = useCallback(async () => {
    if (!path) return
    try { setData(await api<T>(path)); setError('') } catch (e: any) { setError(e.message) } finally { setLoading(false) }
  }, [path])
  useEffect(() => { setLoading(true); load() }, [load, ...deps]) // eslint-disable-line
  return { data, error, loading, reload: load, setData }
}

export function useRunStream(id: number | null, nonce = 0) {
  const [snap, setSnap] = useState<any>(null)
  useEffect(() => {
    if (!id) { setSnap(null); return }
    let logs: any[] = []
    setSnap(null)
    const es = new EventSource(`/api/workflows/${id}/stream?token=${getToken()}`)
    es.onmessage = (e) => { const d = JSON.parse(e.data); logs = [...logs, ...d.logs]; setSnap({ ...d, logs }) }
    es.addEventListener('done', () => es.close())
    es.onerror = () => es.close()
    return () => es.close()
  }, [id, nonce])
  return snap
}

export async function download(path: string, filename: string) {
  const res = await fetch('/api' + path, { headers: { Authorization: `Bearer ${getToken()}` } })
  if (!res.ok) throw new Error('Download failed')
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a'); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url)
}

export const fmt = (v: number | null | undefined, d = 2) => (v == null ? '—' : v.toLocaleString(undefined, { maximumFractionDigits: d }))
export const pct = (v: number | null | undefined) => (v == null ? '—' : `${Math.round(v * 100)}%`)
