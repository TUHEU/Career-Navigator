import React, { useState } from 'react'
import type { ComponentProps, ReactNode } from 'react'
import { Eye, EyeOff, X, Loader2, Inbox, BadgeCheck } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Loaded } from '../hooks'
import type { User } from '../types'
import { initials } from '../api'

export const Brand = ({ size = 42 }: { size?: number }) => (
  <div className="brand"><img src="/logo.png" alt="" style={{ width: size, height: size }} /><span className="grad-text">Career Navigator</span></div>
)

type ButtonProps = ComponentProps<'button'> & { variant?: 'primary' | 'ghost' | 'soft' | 'danger'; size?: 'sm' | 'lg'; block?: boolean; icon?: LucideIcon; loading?: boolean }
export function Button({ variant = 'primary', size, block, icon: Icon, loading, children, className = '', ...rest }: ButtonProps) {
  return (
    <button className={`btn btn-${variant} ${size ? 'btn-' + size : ''} ${block ? 'btn-block' : ''} ${className}`} disabled={loading || rest.disabled} {...rest}>
      {loading ? <Loader2 size={18} className="spin-icon" style={{ animation: 'spin 1s linear infinite' }} /> : Icon && <Icon size={size === 'sm' ? 16 : 19} />}
      {children}
    </button>
  )
}

interface FieldProps { label?: ReactNode; hint?: ReactNode; className?: string }
export function Field({ label, hint, children, className = '' }: FieldProps & { children?: ReactNode }) {
  return <div className={`field ${className}`}>{label && <label>{label}</label>}{children}{hint && <span className="xs faint">{hint}</span>}</div>
}

type InputProps = Omit<ComponentProps<'input'>, 'className'> & FieldProps & { icon?: LucideIcon; password?: boolean; inputClass?: string }
export function Input({ icon: Icon, label, hint, password, className = '', inputClass = '', ...rest }: InputProps) {
  const [show, setShow] = useState(false)
  const box = (
    <div className="input-wrap">
      {Icon && <span className="lead"><Icon size={20} /></span>}
      <input className={`input ${Icon ? 'has-lead' : ''} ${password ? 'has-trail' : ''} ${inputClass}`} type={password && !show ? 'password' : password ? 'text' : rest.type || 'text'} {...rest} />
      {password && <button type="button" className="trail" aria-label="Show or hide password" onClick={() => setShow(!show)}>{show ? <Eye size={20} /> : <EyeOff size={20} />}</button>}
    </div>
  )
  return label || hint ? <Field label={label} hint={hint} className={className}>{box}</Field> : box
}

export const Textarea = ({ label, hint, className = '', ...rest }: ComponentProps<'textarea'> & FieldProps) => <Field label={label} hint={hint} className={className}><textarea className="textarea" {...rest} /></Field>
type Opt = string | number | { value: string | number; label: string }
export const Select = ({ label, options, className = '', ...rest }: ComponentProps<'select'> & FieldProps & { options: Opt[] }) => (
  <Field label={label} className={className}>
    <select className="select" {...rest}>{options.map((o) => (typeof o === 'string' || typeof o === 'number' ? <option key={o} value={o}>{o}</option> : <option key={o.value} value={o.value}>{o.label}</option>))}</select>
  </Field>
)
export const Check = ({ children, ...rest }: ComponentProps<'input'> & { children?: ReactNode }) => <label className="check"><input type="checkbox" {...rest} />{children}</label>
export const Switch = ({ label, hint, ...rest }: ComponentProps<'input'> & { label: ReactNode; hint?: ReactNode }) => (
  <label className="row between" style={{ cursor: 'pointer' }}>
    <span><span className="bold">{label}</span>{hint && <span className="small muted" style={{ display: 'block' }}>{hint}</span>}</span>
    <span className="switch"><input type="checkbox" {...rest} /></span>
  </label>
)

export const Card = ({ title, icon: Icon, action, children, className = '', ...rest }: Omit<ComponentProps<'section'>, 'title'> & { title?: ReactNode; icon?: LucideIcon; action?: ReactNode }) => (
  <section className={`card ${className}`} {...rest}>
    {(title || action) && <div className="card-head"><h3>{Icon && <Icon size={20} />}{title}</h3>{action}</div>}
    {children}
  </section>
)

export const Badge = ({ tone = '', children, icon: Icon }: { tone?: string; children?: ReactNode; icon?: LucideIcon }) => <span className={`badge ${tone}`}>{Icon && <Icon size={13} />}{children}</span>
export const Tags = ({ items = [], have = [], miss = [], limit, verified = [] }: { items?: string[]; have?: string[]; miss?: string[]; limit?: number; verified?: string[] }) => (
  <div className="tags">{(limit ? items.slice(0, limit) : items).map((s) => { const v = verified.some((x) => x.toLowerCase() === s.toLowerCase()); return <span key={s} className={`tag ${have.includes(s) ? 'have' : ''} ${miss.includes(s) ? 'miss' : ''} ${v ? 'ver' : ''}`} title={v ? 'Verified by a skill quiz' : undefined}>{v && <BadgeCheck size={13} />}{s}</span> })}{limit && items.length > limit && <span className="tag">+{items.length - limit}</span>}</div>
)

export function TagInput({ value = [], onChange, placeholder = 'Type and press Enter', suggestions = [] }: { value?: string[]; onChange: (v: string[]) => void; placeholder?: string; suggestions?: string[] }) {
  const [text, setText] = useState('')
  const add = (v: string) => { const t = v.trim(); if (t && !value.some((x) => x.toLowerCase() === t.toLowerCase())) onChange([...value, t]); setText('') }
  return (
    <div className="stack-sm">
      <div className="tags">{value.map((s) => <span key={s} className="tag">{s}<button type="button" aria-label={`Remove ${s}`} onClick={() => onChange(value.filter((x) => x !== s))}><X size={13} /></button></span>)}</div>
      <input className="input sm" value={text} placeholder={placeholder} list="tag-suggest"
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); add(text) } else if (e.key === 'Backspace' && !text && value.length) onChange(value.slice(0, -1)) }}
        onBlur={() => text && add(text)} />
      {suggestions.length > 0 && <datalist id="tag-suggest">{suggestions.map((s) => <option key={s} value={s} />)}</datalist>}
    </div>
  )
}

export const Avatar = ({ user, size = '', name, picture }: { user?: Partial<User> & { picture?: string } | null; size?: string; name?: string; picture?: string }) => {
  const n = name ?? user?.name ?? '', p = picture ?? user?.picture ?? user?.profile?.picture
  return <div className={`avatar ${size}`}>{p ? <img src={p} alt="" /> : initials(n)}</div>
}

export function Modal({ title, onClose, children, wide, footer }: { title: ReactNode; onClose: () => void; children?: ReactNode; wide?: boolean; footer?: ReactNode }) {
  React.useEffect(() => { const k = (e) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={typeof title === 'string' ? title : undefined}>
        <div className="modal-head"><h3 style={{ fontSize: 20 }}>{title}</h3><button className="icon-btn" onClick={onClose} aria-label="Close"><X size={20} /></button></div>
        {children}
        {footer && <div className="row" style={{ justifyContent: 'flex-end', marginTop: 20, gap: 10 }}>{footer}</div>}
      </div>
    </div>
  )
}

type Tab = string | [string, string] | [string, string, LucideIcon]
export const Tabs = ({ tabs, value, onChange }: { tabs: Tab[]; value: string; onChange: (v: string) => void }) => (
  <div className="tabs" role="tablist">{tabs.map((t) => { const [id, label, Icon] = (Array.isArray(t) ? t : [t, t]) as [string, string, LucideIcon?]; return <button key={id} role="tab" className={`tab ${value === id ? 'on' : ''}`} onClick={() => onChange(id)}>{Icon && <Icon size={16} />}{label}</button> })}</div>
)
export const Chips = <V extends string | number>({ options, value, onChange }: { options: (V | [V, string])[]; value: V; onChange: (v: V) => void }) => (
  <div className="chips">{options.map((o) => { const [id, label] = (Array.isArray(o) ? o : [o, String(o)]) as [V, string]; return <button key={id} className={`chip ${value === id ? 'on' : ''}`} onClick={() => onChange(id)}>{label}</button> })}</div>
)

export const Spinner = () => <div className="spinner" />
export const Loading = () => <div className="skeleton-wrap" aria-busy="true" aria-label="Loading"><div className="skeleton h1" /><div className="skeleton-grid"><div className="skeleton card-s" /><div className="skeleton card-s" /><div className="skeleton card-s" /></div></div>
export const Empty = ({ icon: Icon = Inbox, title, children }: { icon?: LucideIcon; title: ReactNode; children?: ReactNode }) => <div className="empty"><Icon size={38} /><b style={{ color: 'var(--text)' }}>{title}</b>{children && <span className="small">{children}</span>}</div>
export const ErrorBox = ({ children }: { children?: ReactNode }) => (children ? <div className="error" role="alert">{children}</div> : null)
function CountUp({ to }: { to: number }) {
  const [n, setN] = useState(0)
  React.useEffect(() => {
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) { setN(to); return }
    let raf = 0; const t0 = performance.now(), dur = 700
    const tick = (t: number) => { const p = Math.min(1, (t - t0) / dur); setN(Math.round(to * (1 - Math.pow(1 - p, 3)))); if (p < 1) raf = requestAnimationFrame(tick) }
    raf = requestAnimationFrame(tick); return () => cancelAnimationFrame(raf)
  }, [to])
  return <>{n}</>
}
export const Stat = ({ icon: Icon, value, label }: { icon?: LucideIcon; value: ReactNode; label: ReactNode }) => <div className="stat">{Icon && <div className="ico"><Icon size={20} /></div>}<b>{typeof value === 'number' ? <CountUp to={value} /> : value}</b><span>{label}</span></div>
export const Progress = ({ value }: { value: number }) => <div className="progress" role="progressbar" aria-valuenow={value}><i style={{ width: `${Math.max(0, Math.min(100, value))}%` }} /></div>
export const Ring = ({ value }: { value: number }) => <div className="ring" style={{ '--p': value } as React.CSSProperties}><b>{value}%</b></div>
export const MatchBadge = ({ score }: { score: number }) => <span className={`match ${score >= 75 ? 'hi' : score >= 50 ? 'mid' : 'lo'}`}>{score}% match</span>

export function PageHead({ title, sub, children }: { title: ReactNode; sub?: ReactNode; children?: ReactNode }) {
  return <div className="page-head"><div><h1>{title}</h1>{sub && <p>{sub}</p>}</div>{children && <div className="row wrap">{children}</div>}</div>
}

export function LoadView<T = any>({ state, children, empty }: { state: Loaded<T> | { data: T | null; loading: boolean; error: string; reload: (s?: boolean) => Promise<void> | void }; children: (data: T) => ReactNode; empty?: ReactNode }) {
  if (state.loading && !state.data) return <Loading />
  if (state.error && !state.data) return <div className="stack"><ErrorBox>{state.error}</ErrorBox><div><Button variant="soft" onClick={() => state.reload()}>Try again</Button></div></div>
  if (empty && Array.isArray(state.data) && !state.data.length) return empty
  return <>{children(state.data as T)}</>
}

export function Confirm({ title, text, onYes, onNo, yes = 'Confirm', danger }: { title: ReactNode; text: ReactNode; onYes: () => void; onNo: () => void; yes?: string; danger?: boolean }) {
  return <Modal title={title} onClose={onNo} footer={<><Button variant="soft" onClick={onNo}>Cancel</Button><Button variant={danger ? 'danger' : 'primary'} onClick={onYes}>{yes}</Button></>}><div className="muted">{text}</div></Modal>
}
