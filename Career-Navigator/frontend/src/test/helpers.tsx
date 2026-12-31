import React from 'react'
import { render } from '@testing-library/react'
import { vi } from 'vitest'
import { AppCtx } from '../ctx'
import type { AppContext } from '../ctx'
import type { User } from '../types'

export const makeUser = (over: Partial<User> = {}): User => ({ id: 'u1', name: 'Amina Tchoumi', email: 'amina@example.com', role: 'job seeker', verified: true, status: 'active', demo: false, guest: false,
  profile: { name: 'Amina Tchoumi', skills: ['Python'], picture: '' }, preferences: { language: 'English', theme: 'dark', email_notifications: true, push_notifications: true, sms_notifications: false },
  created_at: '2026-01-01', last_login_at: null, ...over })

export const makeCtx = (over: Partial<AppContext> = {}): AppContext => ({ user: makeUser(), setUser: vi.fn(), counts: { notifications: 0, messages: 0 }, refreshCounts: vi.fn(), toast: vi.fn(), t: (s: string) => s,
  theme: 'dark', toggleTheme: vi.fn(), signOut: vi.fn(), isGuest: false, lang: 'English', ...over })

export function renderWithApp(ui: React.ReactElement, ctx: Partial<AppContext> = {}) {
  const value = makeCtx(ctx)
  return { ctx: value, ...render(<AppCtx.Provider value={value}>{ui}</AppCtx.Provider>) }
}

/** Replace global fetch with a router: handler(url, init) -> {status?, body}. */
export function mockFetch(handler: (url: string, init: RequestInit) => { status?: number; body?: unknown } | Promise<{ status?: number; body?: unknown }>) {
  const fn = vi.fn(async (url: string, init: RequestInit) => {
    const r = await handler(url, init ?? {})
    return { ok: (r.status ?? 200) < 400, status: r.status ?? 200, json: async () => r.body ?? {}, blob: async () => new Blob(['x']), headers: { get: () => null } } as unknown as Response
  })
  vi.stubGlobal('fetch', fn)
  return fn
}
