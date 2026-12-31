import React, { useState } from 'react'
import { Bell, BookOpen, CheckCheck, ExternalLink, FolderGit2, MessageSquareHeart, Plus, Search, Trash2, Pencil, Send } from 'lucide-react'
import { ago, del, get, patch, post, put } from '../api'
import { go, useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Badge, Button, Card, Confirm, Empty, ErrorBox, Input, LoadView, Modal, PageHead, Select, TagInput, Tags, Textarea } from '../components/ui'

export function Courses() {
  const [q, setQ] = useState('')
  const state = useLoad(() => get('/career/courses?q=' + encodeURIComponent(q)), [q])
  return (
    <>
      <PageHead title="Courses" sub="Free and trusted learning resources, matched to your skills." />
      <div style={{ marginBottom: 18 }}><Input icon={Search} placeholder="Search skill or platform" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search courses" /></div>
      <LoadView state={state} empty={<Empty icon={BookOpen} title="No courses found" />}>
        {(items) => <div className="grid auto">{items.map((c) => (
          <Card key={c.id} className="pad-sm"><div className="stack-sm">
            <div className="row between"><Badge tone={c.recommended ? 'ok' : ''}>{c.recommended ? 'Recommended' : c.level}</Badge><span className="xs faint">{c.platform}</span></div>
            <h4>{c.title}</h4><Tags items={c.skills} />
            <a href={c.url} target="_blank" rel="noopener noreferrer"><Button variant="ghost" size="sm" icon={ExternalLink} block>Open course</Button></a>
          </div></Card>))}</div>}
      </LoadView>
    </>
  )
}

export function Portfolio() {
  const { toast } = useApp()
  const state = useLoad(() => get('/portfolio'), [])
  const [edit, setEdit] = useState<any>(null), [confirm, setConfirm] = useState<any>(null)
  return (
    <>
      <PageHead title="Portfolio" sub="Show recruiters what you've built."><Button icon={Plus} onClick={() => setEdit({ title: '', description: '', url: '', skills: [] })}>Add project</Button></PageHead>
      <LoadView state={state} empty={<Empty icon={FolderGit2} title="Your portfolio is empty">Add a project with a link and the skills you used.</Empty>}>
        {(items) => <div className="grid auto">{items.map((p) => (
          <Card key={p.id}><div className="stack-sm"><h4>{p.title}</h4><p className="muted small">{p.description}</p><Tags items={p.skills} />
            {p.url && <a className="small" href={p.url} target="_blank" rel="noopener noreferrer">{p.url}</a>}
            <div className="row" style={{ justifyContent: 'flex-end' }}><Button size="sm" variant="soft" icon={Pencil} onClick={() => setEdit(p)}>Edit</Button><Button size="sm" variant="danger" icon={Trash2} onClick={() => setConfirm(p)}>Delete</Button></div></div></Card>))}</div>}
      </LoadView>
      {edit && <ProjectForm p={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); state.reload(true); toast('Project saved', 'ok') }} />}
      {confirm && <Confirm danger title="Delete project?" text={`â€œ${confirm.title}â€ will be removed.`} yes="Delete" onNo={() => setConfirm(null)} onYes={async () => { await del(`/portfolio/${confirm.id}`).catch((e) => toast(e.message, 'bad')); setConfirm(null); state.reload(true) }} />}
    </>
  )
}
function ProjectForm({ p, onClose, onSaved }) {
  const [f, setF] = useState(p), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const save = async () => { setBusy(true); setErr(''); try { p.id ? await put(`/portfolio/${p.id}`, f) : await post('/portfolio', f); onSaved() } catch (e: any) { setErr(e.message); setBusy(false) } }
  return (
    <Modal title={p.id ? 'Edit project' : 'New project'} onClose={onClose} footer={<><Button variant="soft" onClick={onClose}>Cancel</Button><Button loading={busy} onClick={save}>Save</Button></>}>
      <div className="stack"><ErrorBox>{err}</ErrorBox><Input label="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /><Textarea label="Description" rows={4} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
        <Input label="Link (GitHub, demoâ€¦)" value={f.url} onChange={(e) => setF({ ...f, url: e.target.value })} /><div className="field"><label>Skills used</label><TagInput value={f.skills || []} onChange={(skills) => setF({ ...f, skills })} /></div></div>
    </Modal>
  )
}

export function Notifications() {
  const { refreshCounts } = useApp()
  const state = useLoad(() => get('/notifications'), [])
  const open = async (n) => { if (!n.read) { await patch(`/notifications/${n.id}`, { read: true }); refreshCounts() } const [page, param] = (n.link || '').split(':'); if (page) go(page, param); else state.reload(true) }
  return (
    <>
      <PageHead title="Notifications" sub="Updates on applications, messages and mentorship."><Button variant="soft" icon={CheckCheck} onClick={async () => { await post('/notifications/read-all'); state.reload(true); refreshCounts() }}>Mark all read</Button></PageHead>
      <LoadView state={state.data ? { ...state, data: state.data.items } : state} empty={<Empty icon={Bell} title="You're all caught up" />}>
        {(items) => <div className="stack-sm">{items.map((n) => (
          <div key={n.id} className={`item click ${n.read ? '' : 'active'}`} onClick={() => open(n)}>
            <div className="grow"><div className="bold">{n.title}</div><div className="small muted">{n.body}</div></div><span className="xs faint">{ago(n.created_at)}</span>
            <button className="icon-btn" style={{ width: 34, height: 34 }} aria-label="Delete notification" onClick={async (e) => { e.stopPropagation(); await del(`/notifications/${n.id}`); state.reload(true); refreshCounts() }}><Trash2 size={16} /></button>
          </div>))}</div>}
      </LoadView>
    </>
  )
}

export function Feedback() {
  const { toast, t } = useApp()
  const [f, setF] = useState({ category: 'General', text: '' }), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const send = async (e) => { e.preventDefault(); setBusy(true); setErr(''); try { await post('/feedback', f); setF({ ...f, text: '' }); toast(t('Thank you for your feedback!'), 'ok') } catch (x: any) { setErr(x.message) } finally { setBusy(false) } }
  return (
    <>
      <PageHead title={t('Feedback')} sub={t('Tell us what to improve. We read every message.')} />
      <Card className="feedback-card" icon={MessageSquareHeart} title={t('Share your thoughts')} style={{ maxWidth: 640 }}>
        <form className="stack feedback-form" onSubmit={send}><ErrorBox>{err}</ErrorBox>
          <Select label={t('Category')} value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} options={['General', 'Feature request', 'Bug report', 'Accessibility'].map((value) => ({ value, label: t(value) }))} />
          <Textarea label={t('Your message')} rows={6} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} maxLength={2000} required />
          <Button className="feedback-submit" type="submit" icon={Send} loading={busy}>{t('Send feedback')}</Button></form>
      </Card>
    </>
  )
}
