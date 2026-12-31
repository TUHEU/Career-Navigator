import { useCallback, useEffect, useRef, useState } from 'react'

// Hash router: "#/jobs/abc" -> { page: 'jobs', param: 'abc' }
const parse = () => {
  const [page = '', param = ''] = location.hash.replace(/^#\/?/, '').split('?')[0].split('/')
  return { page, param }
}
export function useRoute() {
  const [route, setRoute] = useState<{ page: string; param: string }>(parse)
  useEffect(() => {
    const on = () => setRoute(parse())
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return route
}
export const go = (page: string, param = '') => { location.hash = `#/${page}${param ? '/' + param : ''}` }

// Load data with loading / error state and a reload function.
export interface Loaded<T> { data: T | null; loading: boolean; error: string; reload: (silent?: boolean) => Promise<void>; setData: (d: T | null) => void }
export function useLoad<T = any>(fn: () => Promise<T>, deps: unknown[] = []): Loaded<T> {
  const [state, setState] = useState<{ data: T | null; loading: boolean; error: string }>({ data: null, loading: true, error: '' })
  const alive = useRef(true)
  const run = useCallback(async (silent: boolean | undefined = false) => {
    if (!silent) setState((s) => ({ ...s, loading: true, error: '' }))
    try { const data = await fn(); if (alive.current) setState({ data, loading: false, error: '' }) }
    catch (e: any) { if (alive.current) setState((s) => ({ data: silent ? s.data : null, loading: false, error: e.message })) }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  useEffect(() => { alive.current = true; run(); return () => { alive.current = false } }, [run])
  return { ...state, reload: run, setData: (data: T | null) => setState((s) => ({ ...s, data })) }
}

export function useInterval(fn: () => void, ms: number, active = true) {
  const ref = useRef(fn)
  ref.current = fn
  useEffect(() => { if (!active) return; const id = setInterval(() => ref.current(), ms); return () => clearInterval(id) }, [ms, active])
}
