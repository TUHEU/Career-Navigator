import { createContext, useContext } from 'react'
import type { Counts, User } from './types'

export interface AppContext {
  user: User
  setUser: (u: User) => void
  counts: Counts
  refreshCounts: () => Promise<void> | void
  toast: (text: string, tone?: '' | 'ok' | 'bad') => void
  t: (s: string) => string
  theme: 'dark' | 'light'
  toggleTheme: () => void
  signOut: () => Promise<void> | void
  isGuest: boolean
  lang: string
}
export const AppCtx = createContext<AppContext | null>(null)
// Components under <AppCtx.Provider> always have a user; the sign-in screen only uses `t` and `toast`.
export const useApp = () => useContext(AppCtx) as AppContext
