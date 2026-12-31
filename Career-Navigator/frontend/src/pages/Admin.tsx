import React, { useState } from 'react'
import { BrainCircuit, PlugZap, Check, Flag, Megaphone, ScrollText, Search, Send, Trash2, Users as UsersIcon, MessageSquareHeart } from 'lucide-react'
import { ago, del, get, patch, post, put } from '../api'
import { useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Badge, Button, Card, Chips, Confirm, Empty, ErrorBox, Input, LoadView, PageHead, Select, Tabs, Textarea } from '../components/ui'

export function Users() {
  const { toast, user } = useApp()
  const [q, setQ] = useState(''), [role, setRole] = useState(''), [status, setStatus] = useState('')
  const state = useLoad(() => get(`/admin/users?q=${encodeURIComponent(q)}&role=${role}&status=${status}`), [q, role, status])
  const update = async (u, body) => { try { await patch(`/admin/users/${u.id}`, body); toast('Account updated', 'ok'); state.reload(true) } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="Users" sub="Manage accounts, roles and access." />
      <Card className="flat pad-sm" style={{ marginBottom: 18 }}><div className="grid c3"><Input icon={Search} placeholder="Search name or email" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search users" />
        <Select value={role} onChange={(e) => setRole(e.target.value)} aria-label="Role" options={[{ value: '', label: 'All roles' }, 'job seeker', 'recruiter', 'mentor', 'administrator']} /><Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status" options={[{ value: '', label: 'Any status' }, 'active', 'suspended', 'deactivated']} /></div></Card>
      <LoadView state={state} empty={<Empty icon={UsersIcon} title="No users found" />}>
        {(users) => <Card className="pad-sm"><div className="table-wrap"><table className="table"><thead><tr><th>Name</th><th>Role</th><th>Status</th><th>Joined</th><th>Last sign-in</th><th /></tr></thead><tbody>{users.map((u) => (
          <tr key={u.id}><td><b>{u.name}</b><div className="xs muted">{u.email}</div></td>
            <td><select className="select input sm" style={{ width: 150 }} value={u.role} disabled={u.id === user.id} aria-label={`Role of ${u.name}`} onChange={(e) => update(u, { role: e.target.value })}>{['job seeker', 'recruiter', 'mentor', 'administrator'].map((r) => <option key={r}>{r}</option>)}</select></td>
            <td><Badge tone={u.status === 'active' ? 'ok' : 'bad'}>{u.status}</Badge>{u.demo && <Badge>demo</Badge>}{!u.verified && <Badge tone="warn">unverified</Badge>}</td><td className="small muted">{ago(u.created_at)}</td><td className="small muted">{u.last_login_at ? ago(u.last_login_at) : '—'}</td>
            <td style={{ textAlign: 'right' }}>{u.id !== user.id && (u.status === 'active' ? <Button size="sm" variant="danger" onClick={() => update(u, { status: 'suspended' })}>Suspend</Button> : <Button size="sm" variant="soft" onClick={() => update(u, { status: 'active' })}>Activate</Button>)}</td></tr>))}</tbody></table></div></Card>}
      </LoadView>
    </>
  )
}

export function Moderation() {
  const { toast } = useApp()
  const [tab, setTab] = useState('posts')
  const posts = useLoad(() => get('/admin/posts'), []), jobs = useLoad(() => get('/admin/jobs'), []), fb = useLoad(() => get('/admin/feedback'), [])
  const [confirm, setConfirm] = useState<any>(null)
  return (
    <>
      <PageHead title="Moderation" sub="Review reported posts, job listings and user feedback." />
      <div style={{ marginBottom: 18 }}><Tabs value={tab} onChange={setTab} tabs={[['posts', 'Community posts', Flag], ['jobs', 'Jobs', UsersIcon], ['feedback', 'Feedback', MessageSquareHeart]]} /></div>
      {tab === 'posts' && <LoadView state={posts} empty={<Empty icon={Flag} title="No posts" />}>{(items) => <div className="stack-sm">{items.map((p) => (
        <div key={p.id} className={`item ${p.flagged ? 'active' : ''}`}><div className="grow"><div className="small"><b>{p.author}</b> · <span className="muted">{ago(p.created_at)}</span> {p.flagged && <Badge tone="bad" icon={Flag}>Reported</Badge>}</div><div className="small muted">{p.text}</div></div>
          {p.flagged && <Button size="sm" variant="soft" icon={Check} onClick={async () => { await patch(`/admin/posts/${p.id}`); posts.reload(true) }}>Keep</Button>}<Button size="sm" variant="danger" icon={Trash2} onClick={() => setConfirm(p)} aria-label="Delete post" /></div>))}</div>}</LoadView>}
      {tab === 'jobs' && <LoadView state={jobs} empty={<Empty icon={UsersIcon} title="No jobs" />}>{(items) => <Card className="pad-sm"><div className="table-wrap"><table className="table"><thead><tr><th>Job</th><th>Owner</th><th>Status</th><th>Applicants</th><th /></tr></thead><tbody>{items.map((j) => <tr key={j.id}><td><b>{j.title}</b><div className="xs muted">{j.company} · {j.location}</div></td><td className="small">{j.owner}</td><td><Badge tone={j.status === 'open' ? 'ok' : 'bad'}>{j.status}</Badge></td><td>{j.applicants}</td>
        <td style={{ textAlign: 'right' }}><Button size="sm" variant="soft" onClick={async () => { await patch(`/jobs/${j.id}/status`, { status: j.status === 'open' ? 'closed' : 'open' }).catch((e) => toast(e.message, 'bad')); jobs.reload(true) }}>{j.status === 'open' ? 'Close' : 'Reopen'}</Button></td></tr>)}</tbody></table></div></Card>}</LoadView>}
      {tab === 'feedback' && <LoadView state={fb} empty={<Empty icon={MessageSquareHeart} title="No feedback yet" />}>{(items) => <div className="stack-sm">{items.map((f) => (
        <div key={f.id} className="item" style={{ alignItems: 'flex-start' }}><div className="grow"><div className="row wrap" style={{ gap: 8 }}><b>{f.name}</b><Badge>{f.role}</Badge><Badge tone="cyan">{f.category}</Badge><span className="xs faint">{ago(f.created_at)}</span></div><p className="small muted" style={{ marginTop: 6 }}>{f.text}</p></div>
          <select className="select input sm" style={{ width: 140 }} value={f.status} aria-label="Feedback status" onChange={async (e) => { await patch(`/admin/feedback/${f.id}`, { status: e.target.value }); fb.reload(true) }}>{['new', 'reviewing', 'resolved', 'declined'].map((s) => <option key={s}>{s}</option>)}</select></div>))}</div>}</LoadView>}
      {confirm && <Confirm danger title="Delete post?" text="This removes the post and its comments." yes="Delete" onNo={() => setConfirm(null)} onYes={async () => { await del(`/community/${confirm.id}`).catch((e) => toast(e.message, 'bad')); setConfirm(null); posts.reload(true) }} />}
    </>
  )
}

export function Announce() {
  const { toast } = useApp()
  const [f, setF] = useState({ title: '', text: '', audience: 'all' }), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const send = async (e) => { e.preventDefault(); setBusy(true); setErr(''); try { const r = await post('/admin/announce', f); toast(`Sent to ${r.sent} people`, 'ok'); setF({ ...f, title: '', text: '' }) } catch (x: any) { setErr(x.message) } finally { setBusy(false) } }
  return (
    <>
      <PageHead title="Announcements" sub="Send an in-app notification to a group of users." />
      <Card icon={Megaphone} title="New announcement" style={{ maxWidth: 640 }}><form className="stack" onSubmit={send}><ErrorBox>{err}</ErrorBox>
        <Select label="Audience" value={f.audience} onChange={(e) => setF({ ...f, audience: e.target.value })} options={[{ value: 'all', label: 'Everyone' }, { value: 'job seeker', label: 'Job seekers' }, { value: 'recruiter', label: 'Recruiters' }, { value: 'mentor', label: 'Mentors' }]} />
        <Input label="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} maxLength={100} /><Textarea label="Message" rows={4} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} maxLength={400} /><Button icon={Send} loading={busy}>Send announcement</Button></form></Card>
    </>
  )
}

export function Audit() {
  const state = useLoad(() => get('/admin/audit'), [])
  return (
    <>
      <PageHead title="Audit log" sub="Security and administration events." />
      <LoadView state={state} empty={<Empty icon={ScrollText} title="No events yet" />}>{(items) => <Card className="pad-sm"><div className="table-wrap"><table className="table"><thead><tr><th>When</th><th>Action</th><th>Actor</th><th>Subject</th></tr></thead><tbody>{items.map((a) => <tr key={a.id}><td className="small muted">{ago(a.time)}</td><td>{a.action}</td><td className="small">{a.actor}</td><td className="small muted">{a.subject}</td></tr>)}</tbody></table></div></Card>}</LoadView>
    </>
  )
}

export function SystemStatus() {
  const state = useLoad(() => get('/health'), [])
  const h = state.data
  if (!h) return null
  const e = h.engine
  return (
    <Card title="System status" icon={BrainCircuit} action={<Button size="sm" variant="soft" onClick={() => state.reload(true)}>Refresh</Button>}>
      <div className="stack-sm">
        <div className="item"><div className="grow"><b>Core API</b><div className="xs muted">{h.service} · {h.env}</div></div><Badge tone="ok">online</Badge></div>
        <div className="item"><div className="grow"><b>AI engine service</b><div className="xs muted">{e.mode === 'remote' ? `Separate microservice · ${e.url}` : 'Running inside the core process (single-container mode)'}</div></div><Badge tone={e.mode === 'remote' ? (e.reachable ? 'ok' : 'bad') : 'cyan'}>{e.mode === 'remote' ? (e.reachable ? 'online' : 'down — using fallback') : 'in-process'}</Badge></div>
        <div className="item"><div className="grow"><b>AI model</b><div className="xs muted">{h.ai.online ? `${h.ai.provider} · ${h.ai.model}` : 'Built-in career engine'}</div></div><Badge tone={h.ai.online ? 'ok' : 'cyan'}>{h.ai.online ? 'connected' : 'offline mode'}</Badge></div>
        <p className="xs faint">Compute calls since start — engine: {e.remote} · in-process: {e.local} · fallbacks: {e.fallback}</p>
      </div>
    </Card>
  )
}

export function AiSettings() {
  const { toast } = useApp()
  const state = useLoad(() => get('/admin/ai'), [])
  const [f, setF] = useState<any>({ provider: 'auto', openrouter_key: '', openrouter_model: '' }), [busy, setBusy] = useState(''), [res, setRes] = useState<any>(null), [err, setErr] = useState('')
  React.useEffect(() => { if (state.data) setF((x: any) => ({ ...x, provider: state.data.provider, openrouter_model: state.data.openrouter_model })) }, [state.data])
  const d = state.data
  const save = async () => {
    setBusy('save'); setErr(''); setRes(null)
    try { const body: any = { provider: f.provider, openrouter_model: f.openrouter_model }; if (f.openrouter_key.trim()) body.openrouter_key = f.openrouter_key.trim(); await put('/admin/ai', body); setF({ ...f, openrouter_key: '' }); state.reload(true); toast('AI settings saved', 'ok') }
    catch (e: any) { setErr(e.message) } finally { setBusy('') }
  }
  const test = async () => { setBusy('test'); setRes(null); try { setRes(await post('/admin/ai/test')) } catch (e: any) { setErr(e.message) } finally { setBusy('') } }
  return (
    <>
      <PageHead title="AI settings" sub="Connect a language model for the assistant, CV writing, cover letters, interview feedback and job posts.">{d && <Badge tone={d.active.online ? 'ok' : 'cyan'} icon={BrainCircuit}>{d.active.online ? `${d.active.provider} · ${d.active.model}` : 'Built-in engine'}</Badge>}</PageHead>
      <LoadView state={state}>{() => (
        <div className="split">
          <Card title="Provider" icon={PlugZap}><div className="stack">
            <ErrorBox>{err}</ErrorBox>
            <div className="field"><label>Mode</label><Chips options={[['auto', 'Automatic'], ['openrouter', 'OpenRouter'], ['anthropic', 'Anthropic'], ['offline', 'Offline only']]} value={f.provider} onChange={(provider) => setF({ ...f, provider })} /></div>
            <Input password label={`OpenRouter API key ${d.openrouter_key ? `(saved: ${d.openrouter_key}, from ${d.key_source.openrouter})` : ''}`} placeholder="sk-or-v1-…" value={f.openrouter_key} onChange={(e) => setF({ ...f, openrouter_key: e.target.value })} autoComplete="off" hint="Leave empty to keep the saved key. The key is stored on your server and never shown again." />
            <Input label="Model" list="models" value={f.openrouter_model} onChange={(e) => setF({ ...f, openrouter_model: e.target.value })} hint="Any model id from openrouter.ai/models" />
            <datalist id="models">{['openrouter/auto', 'openai/gpt-4o-mini', 'anthropic/claude-3.5-haiku', 'google/gemini-2.0-flash-001', 'meta-llama/llama-3.3-70b-instruct'].map((m) => <option key={m} value={m} />)}</datalist>
            <div className="row wrap"><Button loading={busy === 'save'} onClick={save}>Save</Button><Button variant="soft" loading={busy === 'test'} onClick={test}>Test connection</Button></div>
            {res && <div className={res.ok ? 'notice' : 'error'} role="status">{res.ok ? '✅ ' : '⚠️ '}{res.message}</div>}
          </div></Card>
          <Card title="What the AI powers" icon={BrainCircuit}><ul className="small muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.9 }}>
            <li>AI assistant chat (careers, jobs, app help)</li><li>CV summary and bullet polishing, in English or French</li><li>Cover-letter drafts for each job</li><li>Interview-answer coaching</li><li>Recruiter job-post writer</li></ul>
            <hr className="divider" style={{ margin: '14px 0' }} /><p className="small muted">Without a key everything still works with the built-in career engine (skill graph, A*, genetic algorithm, neural job-fit). With a key, answers become richer; if the provider is unreachable the app falls back automatically.</p>
            <p className="small muted" style={{ marginTop: 10 }}>🔐 Treat your API key like a password: never post it in chat or commit it to Git.</p></Card>
        </div>)}</LoadView>
    </>
  )
}
