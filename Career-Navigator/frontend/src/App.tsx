import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { Bell, ChevronDown, LogOut, Menu, MessageSquareHeart, Moon, Settings, Sun, UserPlus, Grid3x3 } from 'lucide-react'
import { get, post, put } from './api'
import { AppCtx, useApp } from './ctx'
import type { AppContext } from './ctx'
import type { NavItem } from './nav'
import type { AuthResult, Counts, Toast as ToastItem, User } from './types'
import { makeT } from './i18n'
import { go, useInterval, useRoute } from './hooks'
import { NAV, TABS, navFor } from './nav'
import { Avatar, Brand, Button, Loading } from './components/ui'
import Auth from './pages/Auth'
import Splash from './components/Splash'
import PublicProfile from './pages/Public'
import CallLayer from './components/CallLayer'
import { RealtimeProvider } from './realtime'
import Dashboard from './pages/Dashboard'
import { Applications, Jobs, Saved } from './pages/Jobs'
import Studio from './pages/Studio'
import Resume from './pages/Resume'
import { Courses, Feedback, Notifications, Portfolio } from './pages/Misc'
import { Mentees, Mentors, Requests } from './pages/Mentors'
import Messages from './pages/Messages'
import Community from './pages/Community'
import Assistant from './pages/Assistant'
import Profile from './pages/Profile'
import { Applicants, Postings, Ranking, Talent } from './pages/Recruiter'
import { AiSettings, Announce, Audit, Moderation, Users } from './pages/Admin'
import { Health, Placements, Queues, Travel, Trips } from './pages/Services'

const PAGES = {
  dashboard: Dashboard, jobs: Jobs, applications: Applications, saved: Saved, studio: Studio, resume: Resume, portfolio: Portfolio, courses: Courses, mentors: Mentors,
  requests: Requests, mentees: Mentees, messages: Messages, community: Community, assistant: Assistant, notifications: Notifications, profile: Profile, feedback: Feedback,
  travel: Travel, trips: Trips, health: Health, queues: Queues, placements: Placements,
  postings: Postings, applicants: Applicants, talent: Talent, ranking: Ranking, ai: AiSettings, users: Users, moderation: Moderation, announce: Announce, audit: Audit,
}
const EXTRA = { notifications: 'Notifications', profile: 'Profile & settings', feedback: 'Feedback' }

export default function App() {
  const [user, setUser] = useState<User | null>(null), [counts, setCounts] = useState<Counts>({ notifications: 0, messages: 0 }), [booting, setBooting] = useState(true)
  const [theme, setTheme] = useState(() => localStorage.getItem('cn-theme') || 'dark')
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const [splash, setSplash] = useState(() => !sessionStorage.getItem('cn-splash') && !location.hash.startsWith('#/u/'))
  const route = useRoute()

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('cn-theme', theme)
    const phone = window.matchMedia?.('(max-width: 900px)').matches
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'light' ? '#eef4fb' : phone ? '#111a23' : '#060b1a')
  }, [theme])
  useEffect(() => {
    const ripple = (event: PointerEvent) => {
      if (!(event.target instanceof Element)) return
      const button = event.target.closest('button') as HTMLButtonElement | null
      if (!button || button.disabled || button.dataset.noRipple === 'true') return
      const rect = button.getBoundingClientRect()
      const diameter = Math.max(rect.width, rect.height) * 1.8
      const layer = document.createElement('span')
      const wave = document.createElement('span')
      layer.className = 'tap-ripple'
      layer.setAttribute('aria-hidden', 'true')
      wave.className = 'tap-ripple-wave'
      wave.style.width = `${diameter}px`
      wave.style.height = `${diameter}px`
      wave.style.left = `${event.clientX - rect.left - diameter / 2}px`
      wave.style.top = `${event.clientY - rect.top - diameter / 2}px`
      layer.appendChild(wave)
      button.classList.add('tap-ripple-host')
      button.appendChild(layer)
      wave.addEventListener('animationend', () => layer.remove(), { once: true })
      window.setTimeout(() => layer.remove(), 900)
    }
    document.addEventListener('pointerdown', ripple, { passive: true })
    return () => document.removeEventListener('pointerdown', ripple)
  }, [])
  useEffect(() => { get('/auth/me').then((r) => { setUser(r.user); setCounts(r.counts); applyPrefs(r.user) }).catch(() => {}).finally(() => setBooting(false)) }, [])
  const applyPrefs = (u?: User | null) => { if (u?.preferences?.theme && !localStorage.getItem('cn-theme-manual')) setTheme(u.preferences.theme) }

  const toast = useCallback((text: string, tone: '' | 'ok' | 'bad' = '') => {
    const id = Math.random(); setToasts((t) => [...t, { id, text, tone }]); setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3600)
  }, [])
  const refreshCounts = useCallback(() => get('/auth/me').then((r) => { setCounts(r.counts); setUser(r.user) }).catch(() => {}), [])
  useInterval(refreshCounts, 45000, !!user && user.role !== 'guest')   // live updates arrive over the WebSocket; this is only a safety net

  const onAuthed = (r: AuthResult) => { setUser(r.user); setCounts(r.counts); applyPrefs(r.user); if (!location.hash || location.hash === '#/') go('dashboard') }
  const signOut = async () => { await post('/auth/logout').catch(() => {}); setUser(null); location.hash = ''; }
  const toggleTheme = () => { const n = theme === 'dark' ? 'light' : 'dark'; setTheme(n); localStorage.setItem('cn-theme-manual', '1'); if (user && user.role !== 'guest') put('/preferences', { theme: n }).catch(() => {}) }
  const lang = user?.preferences?.language || 'English'
  const t = useMemo(() => makeT(lang), [lang])
  const ctx = useMemo(() => ({ user, setUser, counts, refreshCounts, toast, t, theme, toggleTheme, signOut, isGuest: user?.role === 'guest', lang }), [user, counts, theme, toast, t, lang]) // eslint-disable-line

  if (splash) return <Splash ready={!booting} onDone={() => { sessionStorage.setItem('cn-splash', '1'); setSplash(false) }} />
  if (route.page === 'u' && route.param) return <><div className="app-bg" /><PublicProfile slug={route.param} /></>
  if (booting) return <><div className="app-bg" /><Loading /></>
  if (!user) return <AppCtx.Provider value={{ t: makeT('English'), toast } as unknown as AppContext}><div className="app-bg" /><Auth onAuthed={onAuthed} /><Toasts toasts={toasts} /></AppCtx.Provider>
  return <AppCtx.Provider value={ctx as AppContext}><div className="app-bg" /><RealtimeProvider><Shell route={route} /><CallLayer /></RealtimeProvider><Toasts toasts={toasts} /></AppCtx.Provider>
}

const Toasts = ({ toasts }: { toasts: ToastItem[] }) => <div className="toasts" aria-live="polite">{toasts.map((x) => <div key={x.id} className={`toast ${x.tone}`}>{x.text}</div>)}</div>

function Shell({ route }: { route: { page: string; param: string } }) {
  const { user, counts, t, theme, toggleTheme, signOut, isGuest } = useApp()
  const [open, setOpen] = useState(false), [menu, setMenu] = useState(false)
  const allowed = navFor(user.role)
  const pageId = PAGES[route.page] ? route.page : 'dashboard'
  const permitted = allowed.some((n) => n[0] === pageId) || (EXTRA[pageId] && !isGuest) ? pageId : 'dashboard'
  const Page = PAGES[permitted]
  const label = (NAV.find((n) => n[0] === permitted)?.[1]) || EXTRA[permitted] || 'Dashboard'
  useEffect(() => { setOpen(false); setMenu(false); window.scrollTo(0, 0) }, [route.page])
  useEffect(() => { if (route.page && permitted !== route.page) go('dashboard') }, [route.page, permitted])

  const groups: [string, NavItem[]][] = []
  allowed.forEach((n) => { let g = groups.find((x) => x[0] === n[4]); if (!g) groups.push((g = [n[4], []])); g[1].push(n) })
  const badge = (id) => (id === 'messages' ? counts.messages : 0)
  const tabs = (TABS[user.role] || TABS.guest).map((id) => NAV.find((n) => n[0] === id)).filter(Boolean) as NavItem[] as NavItem[]

  return (
    <div className="shell">
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <Brand />
        <nav className="nav" aria-label="Main">
          {groups.map(([g, items]) => (
            <React.Fragment key={g}>
              <div className="nav-label">{g}</div>
              {items.map(([id, name, Icon]) => (
                <button key={id} className={`nav-item ${permitted === id ? 'on' : ''}`} onClick={() => go(id)}>
                  <Icon size={19} />{t(name)}{badge(id) > 0 && <span className="pill">{badge(id)}</span>}
                </button>
              ))}
            </React.Fragment>
          ))}
        </nav>
        <div style={{ marginTop: 'auto' }} className="nav">
          {!isGuest && <button className={`nav-item ${permitted === 'feedback' ? 'on' : ''}`} onClick={() => go('feedback')}><MessageSquareHeart size={19} />{t('Feedback')}</button>}
          {isGuest
            ? <Button icon={UserPlus} block onClick={signOut}>{t('Create Account')}</Button>
            : <button className="nav-item" onClick={signOut}><LogOut size={19} />{t('Sign out')}</button>}
        </div>
      </aside>

      <div className={`main ${permitted === 'messages' && route.param ? 'chat-open' : ''}`}>
        <header className="topbar">
          <div className="row">
            <button className="icon-btn menu-btn" aria-label="Menu" onClick={() => setOpen(true)}><Menu size={20} /></button>
            <div className="mobile-brand"><Brand size={30} /></div>
            <span className="crumb">Workspace / <b>{t(label)}</b></span>
          </div>
          <div className="row">
            <button className="icon-btn" onClick={toggleTheme} aria-label={theme === 'dark' ? t('Light mode') : t('Dark mode')} title={theme === 'dark' ? t('Light mode') : t('Dark mode')}>{theme === 'dark' ? <Sun size={19} /> : <Moon size={19} />}</button>
            {!isGuest && (
              <button className="icon-btn" aria-label="Notifications" onClick={() => go('notifications')}>
                <Bell size={19} />{counts.notifications > 0 && <span className="pill" style={{ position: 'absolute', top: -5, right: -5, background: 'var(--cyan)', color: 'var(--on-cyan)', borderRadius: 99, fontSize: 10, fontWeight: 700, padding: '1px 6px' }}>{counts.notifications > 99 ? '99+' : counts.notifications}</span>}
              </button>
            )}
            <div style={{ position: 'relative' }}>
              <button className="row" style={{ background: 'none', border: 0, gap: 8 }} onClick={() => setMenu(!menu)} aria-label="Account menu" aria-expanded={menu}>
                <span className="account-avatar-wrap"><Avatar user={user} size="sm" />{counts.notifications > 0 && <span className="account-notif-badge">{counts.notifications > 99 ? '99+' : counts.notifications}</span>}</span><ChevronDown size={16} className="muted" />
              </button>
              {menu && (
                <div className="menu" role="menu">
                  <div style={{ padding: '10px 13px' }}><div className="bold">{user.name}</div><div className="xs muted">{isGuest ? 'Guest' : user.email}</div><span className="badge cyan" style={{ marginTop: 8 }}>{isGuest ? 'guest' : user.role}</span></div>
                  <hr className="divider" />
                  <button className="menu-mobile-only" onClick={toggleTheme}>{theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}{theme === 'dark' ? t('Light mode') : t('Dark mode')}</button>
                  {!isGuest && <button className="menu-mobile-only" onClick={() => go('notifications')}><Bell size={18} />{t('Notifications')}{counts.notifications > 0 && <span className="menu-notif-count">{counts.notifications > 99 ? '99+' : counts.notifications}</span>}</button>}
                  {!isGuest && <button onClick={() => go('profile')}><Settings size={18} />{t('Profile & settings')}</button>}
                  {!isGuest && <button onClick={() => go('feedback')}><MessageSquareHeart size={18} />{t('Feedback')}</button>}
                  <button onClick={signOut}>{isGuest ? <UserPlus size={18} /> : <LogOut size={18} />}{isGuest ? t('Create Account') : t('Sign out')}</button>
                </div>
              )}
            </div>
          </div>
        </header>
        <div className="mobile-context">
          <div><strong>{t(label)}</strong><span>{user.name}</span></div>
        </div>
        <main className="content" id="content">
          {isGuest && (
            <div className="guest-bar"><span>👋 You're browsing as a guest. Create a free account to apply, save jobs, build your CV and message mentors.</span><Button size="sm" icon={UserPlus} onClick={signOut}>{t('Create Account')}</Button></div>
          )}
          <div className="page-enter" key={permitted}><Page param={route.param} /></div>
        </main>
      </div>

      <nav className="bottom-nav" aria-label="Quick navigation">
        {tabs.map(([id, name, Icon]) => <button key={id} className={`bn ${permitted === id ? 'on' : ''}`} onClick={() => go(id)}><Icon size={21} />{t(name).split(' ')[0]}{badge(id) > 0 && <span className="pill">{badge(id)}</span>}</button>)}
        <button className="bn" onClick={() => setOpen(true)}><Grid3x3 size={21} />More</button>
      </nav>
    </div>
  )
}

