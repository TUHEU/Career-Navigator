import React, { useEffect, useState } from 'react'
import type { LucideIcon } from 'lucide-react'
import { ArrowLeft, Briefcase, Building2, GraduationCap, KeyRound, LogIn, Lock, Mail, Sparkles, User, UserRound, UserPlus, Users, ShieldCheck } from 'lucide-react'
import { get, post } from '../api'
import type { AuthResult } from '../types'
import { Button, Check, ErrorBox, Input, Select } from '../components/ui'
import { useApp } from '../ctx'

const ROLES: [string, string, LucideIcon][] = [['job seeker', 'Job seeker', GraduationCap], ['recruiter', 'Recruiter', Building2], ['mentor', 'Mentor', Users]]

export default function Auth({ onAuthed }: { onAuthed: (r: AuthResult) => void }) {
  const { t } = useApp()
  const [mode, setMode] = useState('login') // login | register | verify | forgot | reset
  const [f, setF] = useState({ name: '', email: '', password: '', role: 'job seeker', company: '', title: '', remember: true, code: '' })
  const [err, setErr] = useState(''), [info, setInfo] = useState(''), [busy, setBusy] = useState(''), [preview, setPreview] = useState('')
  const [dev, setDev] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  useEffect(() => { get('/health').then((h) => setDev(h.env !== 'production')).catch(() => {}) }, [])
  const go = (m) => { setMode(m); setErr(''); setInfo(''); setPreview('') }
  const run = (key: string, fn: () => Promise<unknown>) => async (e?: React.FormEvent) => {
    e?.preventDefault(); setErr(''); setBusy(key)
    try { await fn() } catch (ex: any) {
      if (ex.detail?.needs_verification) { setPreview(ex.detail.preview_code || ''); setMode('verify'); setInfo('Please verify your email first — we sent you a new code.') }
      else setErr(ex.message)
    } finally { setBusy('') }
  }

  const login = run('login', async () => { const r = await post('/auth/login', { email: f.email, password: f.password, remember: f.remember }); onAuthed(r) })
  const guest = run('guest', async () => onAuthed(await post('/auth/guest')))
  const demo = (role) => run('demo' + role, async () => onAuthed(await post('/auth/demo', { role })))()
  const register = run('register', async () => {
    const r = await post('/auth/register', { name: f.name, email: f.email, password: f.password, role: f.role, company: f.company, title: f.title })
    setPreview(r.preview_code || ''); setInfo(r.message); setMode('verify')
  })
  const verify = run('verify', async () => onAuthed(await post('/auth/verify', { email: f.email, code: f.code })))
  const resend = run('resend', async () => { const r = await post('/auth/resend-code', { email: f.email }); setPreview(r.preview_code || ''); setInfo(r.message) })
  const forgot = run('forgot', async () => { const r = await post('/auth/forgot-password', { email: f.email }); setPreview(r.preview_code || ''); setInfo(r.message); setMode('reset') })
  const reset = run('reset', async () => { const r = await post('/auth/reset-password', { email: f.email, code: f.code, password: f.password }); setF({ ...f, password: '', code: '' }); go('login'); setInfo(r.message) })

  const Header = ({ sub }: { sub: string }) => (
    <div className="auth-top">
      <img className="auth-logo" src="/logo.png" alt="Career Navigator" />
      <h1 className="grad-text">Career Navigator</h1>
      <p className="muted">{sub} </p>
    </div>
  )

  return (
    <main className="auth">
      <div className="auth-box">
        {mode === 'login' && <Header sub={`${t('Welcome back!')} 👋`} />}
        {mode === 'register' && <Header sub={t('Create your account')} />}
        {!['login', 'register'].includes(mode) && <Header sub={mode === 'verify' ? t('Verify your email') : t('Reset password')} />}

        {mode === 'login' && (
          <>
            <form className="card auth-card" onSubmit={login}>
              <div><h2>{t('Sign In')}</h2><p className="muted small" style={{ marginTop: 4 }}>{t('Enter your credentials to continue')}</p></div>
              {info && <div className="notice">{info}</div>}
              <ErrorBox>{err}</ErrorBox>
              <Input icon={Mail} type="email" autoComplete="email" placeholder={t('Email Address')} value={f.email} onChange={set('email')} required aria-label="Email" />
              <Input icon={Lock} password autoComplete="current-password" placeholder={t('Password')} value={f.password} onChange={set('password')} required aria-label="Password" />
              <div className="row between">
                <Check checked={f.remember} onChange={set('remember')}>{t('Remember me')}</Check>
                <button type="button" className="link-btn" onClick={() => go('forgot')}>{t('Forgot Password?')}</button>
              </div>
              <Button size="lg" block icon={LogIn} loading={busy === 'login'}>{t('Sign In')}</Button>
            </form>
            <div className="or">{t('or')}</div>
            <Button variant="ghost" size="lg" block icon={UserRound} loading={busy === 'guest'} onClick={guest}>{t('Continue as Guest')}</Button>
            {dev && (
              <div className="stack-sm center">
                <span className="xs faint">Explore with a demo account</span>
                <div className="demo-row">
                  {[['job seeker', 'Job seeker'], ['recruiter', 'Recruiter'], ['mentor', 'Mentor'], ['administrator', 'Admin']].map(([r, l]) => (
                    <Button key={r} variant="soft" size="sm" loading={busy === 'demo' + r} onClick={() => demo(r)}>{l}</Button>
                  ))}
                </div>
              </div>
            )}
            <p className="auth-foot">{t("Don't have an account?")} <button className="link-btn" onClick={() => go('register')}>{t('Create Account')}</button></p>
          </>
        )}

        {mode === 'register' && (
          <>
            <form className="card auth-card" onSubmit={register}>
              <h2>{t('Create your account')}</h2>
              <ErrorBox>{err}</ErrorBox>
              <div className="field"><label>{t('I am a…')}</label>
                <div className="role-pick">{ROLES.map(([id, label, Icon]) => <button type="button" key={id} className={`role-opt ${f.role === id ? 'on' : ''}`} onClick={() => setF({ ...f, role: id })}><Icon size={22} />{t(label)}</button>)}</div>
              </div>
              <Input icon={User} placeholder={t('Full name')} value={f.name} onChange={set('name')} required minLength={2} autoComplete="name" aria-label="Full name" />
              <Input icon={Mail} type="email" placeholder={t('Email Address')} value={f.email} onChange={set('email')} required autoComplete="email" aria-label="Email" />
              {f.role === 'recruiter' && <Input icon={Building2} placeholder={t('Company')} value={f.company} onChange={set('company')} required aria-label="Company" />}
              {f.role === 'mentor' && <Input icon={Briefcase} placeholder="Your title (e.g. Senior Developer)" value={f.title} onChange={set('title')} aria-label="Title" />}
              <Input icon={Lock} password placeholder={t('Password')} value={f.password} onChange={set('password')} required autoComplete="new-password" hint="At least 8 characters, with a letter and a number." aria-label="Password" />
              <Button size="lg" block icon={UserPlus} loading={busy === 'register'}>{t('Create Account')}</Button>
            </form>
            <p className="auth-foot">{t('Already have an account?')} <button className="link-btn" onClick={() => go('login')}>{t('Sign in')}</button></p>
          </>
        )}

        {mode === 'verify' && (
          <form className="card auth-card" onSubmit={verify}>
            <div><h2>{t('Verify your email')}</h2><p className="muted small" style={{ marginTop: 4 }}>Enter the 6-digit code sent to <b>{f.email}</b>.</p></div>
            {info && <div className="notice">{info}</div>}
            {preview && <div className="notice warn small"><b>Development mode:</b> no email server is configured, so your code is <b style={{ letterSpacing: 3 }}>{preview}</b></div>}
            <ErrorBox>{err}</ErrorBox>
            <input className="input code-input" inputMode="numeric" maxLength={6} placeholder="••••••" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value.replace(/\D/g, '') })} autoFocus aria-label="Verification code" />
            <Button size="lg" block icon={ShieldCheck} loading={busy === 'verify'} disabled={f.code.length !== 6}>{t('Verify')}</Button>
            <div className="row between"><button type="button" className="link-btn" onClick={resend}>Resend code</button><button type="button" className="link-btn" onClick={() => go('login')}>{t('Back')}</button></div>
          </form>
        )}

        {mode === 'forgot' && (
          <form className="card auth-card" onSubmit={forgot}>
            <div><h2>{t('Forgot Password?')}</h2><p className="muted small" style={{ marginTop: 4 }}>We'll email you a 6-digit code to choose a new password.</p></div>
            <ErrorBox>{err}</ErrorBox>
            <Input icon={Mail} type="email" placeholder={t('Email Address')} value={f.email} onChange={set('email')} required aria-label="Email" />
            <Button size="lg" block icon={KeyRound} loading={busy === 'forgot'}>Send code</Button>
            <button type="button" className="link-btn center" onClick={() => go('login')}><ArrowLeft size={14} style={{ verticalAlign: -2 }} /> {t('Back')}</button>
          </form>
        )}

        {mode === 'reset' && (
          <form className="card auth-card" onSubmit={reset}>
            <div><h2>{t('Reset password')}</h2><p className="muted small" style={{ marginTop: 4 }}>{info}</p></div>
            {preview && <div className="notice warn small"><b>Development mode:</b> your code is <b style={{ letterSpacing: 3 }}>{preview}</b></div>}
            <ErrorBox>{err}</ErrorBox>
            <input className="input code-input" inputMode="numeric" maxLength={6} placeholder="••••••" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value.replace(/\D/g, '') })} aria-label="Reset code" />
            <Input icon={Lock} password placeholder="New password" value={f.password} onChange={set('password')} required autoComplete="new-password" aria-label="New password" />
            <Button size="lg" block icon={KeyRound} loading={busy === 'reset'} disabled={f.code.length !== 6}>{t('Reset password')}</Button>
            <button type="button" className="link-btn center" onClick={() => go('login')}>{t('Back')}</button>
          </form>
        )}
      </div>
    </main>
  )
}
