import React, { useEffect, useMemo, useState } from 'react'
import { Bookmark, BookmarkCheck, Briefcase, Building2, Calendar, Clock, MapPin, Search, Send, Sparkles, Trash2, Wallet, Wifi, ClipboardList, CheckCircle2, List, Map as MapIcon } from 'lucide-react'
import { ago, del, get, money, post, put } from '../api'
import { go, useLoad } from '../hooks'
import { useApp } from '../ctx'
import type { Job } from '../types'
import MapSlot from '../components/MapSlot'
import type { MapMarker } from '../components/MapSlot'
import { Badge, Button, Card, Chips, Confirm, Empty, ErrorBox, Input, LoadView, MatchBadge, Modal, PageHead, Select, Tags, Textarea, Loading } from '../components/ui'

const FLOW = ['Application sent', 'Under review', 'Shortlisted', 'Interview', 'Offer', 'Hired']
export const StatusBadge = ({ status }: { status: string }) => <Badge tone={{ 'Not selected': 'bad', Hired: 'ok', Offer: 'ok', Interview: 'violet', Shortlisted: 'cyan', 'Under review': 'warn' }[status] || ''}>{status}</Badge>
export const Timeline = ({ status }) => {
  const rejected = status === 'Not selected', idx = FLOW.indexOf(status)
  return <div className="timeline">{FLOW.map((s, i) => <div key={s} className={`tl-step ${i <= idx && !rejected ? 'done' : ''}`}>{s.replace('Application ', '')}</div>)}{rejected && <div className="tl-step bad">Not selected</div>}</div>
}

function JobCard({ job, onOpen, onSave }: { job: Job; onOpen: (j: Job) => void; onSave: (j: Job) => void }) {
  const { isGuest } = useApp()
  return (
    <article className="job" onClick={() => onOpen(job)}>
      <div className="row" style={{ alignItems: 'flex-start' }}>
        <div className="logo-sq">{job.company[0]}</div>
        <div className="grow"><h4>{job.title}</h4><div className="small muted">{job.company}</div></div>
        {job.match && <MatchBadge score={job.match.score} />}
        {!isGuest && <button className="icon-btn" style={{ width: 36, height: 36 }} aria-label={job.saved ? 'Remove from saved' : 'Save job'} onClick={(e) => { e.stopPropagation(); onSave(job) }}>{job.saved ? <BookmarkCheck size={18} color="var(--cyan)" /> : <Bookmark size={18} />}</button>}
      </div>
      <div className="row wrap small muted" style={{ gap: 14 }}>
        <span className="row" style={{ gap: 5 }}><MapPin size={14} />{job.location}</span>
        {job.remote && <span className="row" style={{ gap: 5 }}><Wifi size={14} />Remote friendly</span>}
        {job.salary_max > 0 && <span className="row" style={{ gap: 5 }}><Wallet size={14} />{money(job.salary_min)}{job.salary_min ? ' – ' : ''}{money(job.salary_max)}</span>}
      </div>
      <Tags items={job.skills} have={job.match?.matched || []} limit={5} />
      <div className="row between"><div className="row wrap" style={{ gap: 6 }}><Badge tone="cyan">{job.type}</Badge><Badge>{job.level}</Badge>{job.featured && <Badge tone="violet">Featured</Badge>}{job.application && <StatusBadge status={job.application.status} />}</div><span className="xs faint">{ago(job.created_at)}</span></div>
    </article>
  )
}

export function JobDetail({ id, onClose, onChanged }: { id: string; onClose: () => void; onChanged?: () => void }) {
  const { user, toast, isGuest, signOut } = useApp()
  const state = useLoad(() => get<Job>(`/jobs/${id}`), [id])
  const [applying, setApplying] = useState(false)
  if (state.loading && !state.data) return <Modal title="Job" onClose={onClose}><Loading /></Modal>
  if (state.error && !state.data) return <Modal title="Job" onClose={onClose}><ErrorBox>{state.error}</ErrorBox></Modal>
  const j = state.data as Job
  const save = async () => { try { j.saved ? await del(`/saved-jobs/${j.id}`) : await put(`/saved-jobs/${j.id}`); state.reload(true); onChanged?.() } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <Modal title={j.title} onClose={onClose} wide>
      <div className="stack">
        <div className="row"><div className="logo-sq">{j.company[0]}</div><div className="grow"><b>{j.company}</b><div className="small muted">{j.location}{j.remote ? ' · Remote friendly' : ''} · posted {ago(j.created_at)}</div></div>{j.match && <MatchBadge score={j.match.score} />}</div>
        <div className="row wrap"><Badge tone="cyan">{j.type}</Badge><Badge>{j.level}</Badge>{j.min_years > 0 && <Badge icon={Clock}>{j.min_years}+ yrs</Badge>}{j.salary_max > 0 && <Badge icon={Wallet}>{money(j.salary_min)}{j.salary_min ? ' – ' : ''}{money(j.salary_max)} / month</Badge>}{j.deadline && <Badge icon={Calendar}>Apply by {j.deadline}</Badge>}{j.status === 'closed' && <Badge tone="bad">Closed</Badge>}</div>
        {j.match && (
          <div className="notice"><b>Your fit: {j.match.level}.</b> {j.match.missing.length ? <>Skills to add: <b>{j.match.missing.join(', ')}</b>. <button className="link-btn" onClick={() => go('studio')}>Plan your learning</button></> : 'You cover every required skill. 🎉'}</div>
        )}
        <div><h4 style={{ marginBottom: 8 }}>About the role</h4><p className="muted" style={{ whiteSpace: 'pre-line' }}>{j.description}</p></div>
        {j.responsibilities?.length > 0 && <div><h4 style={{ marginBottom: 8 }}>What you'll do</h4><ul className="muted" style={{ margin: 0, paddingLeft: 20 }}>{j.responsibilities.map((r) => <li key={r}>{r}</li>)}</ul></div>}
        {j.requirements?.length > 0 && <div><h4 style={{ marginBottom: 8 }}>What we're looking for</h4><ul className="muted" style={{ margin: 0, paddingLeft: 20 }}>{j.requirements.map((r) => <li key={r}>{r}</li>)}</ul></div>}
        <div><h4 style={{ marginBottom: 8 }}>Required skills</h4><Tags items={j.skills} have={j.match?.matched || []} miss={j.match?.missing || []} />{j.nice_skills?.length > 0 && <><h4 style={{ margin: '14px 0 8px' }}>Nice to have</h4><Tags items={j.nice_skills} /></>}</div>
        <div className="row wrap" style={{ justifyContent: 'flex-end' }}>
          {!isGuest && user.role === 'job seeker' && <Button variant="soft" icon={j.saved ? BookmarkCheck : Bookmark} onClick={save}>{j.saved ? 'Saved' : 'Save'}</Button>}
          {user.role === 'job seeker' && (j.application ? <Button disabled icon={CheckCircle2}>Applied · {j.application.status}</Button> : <Button icon={Send} disabled={j.status !== 'open'} onClick={() => setApplying(true)}>Apply now</Button>)}
          {isGuest && <Button icon={Send} onClick={signOut}>Create an account to apply</Button>}
        </div>
      </div>
      {applying && <ApplyModal job={j} onClose={() => setApplying(false)} onDone={() => { setApplying(false); state.reload(true); onChanged?.() }} />}
    </Modal>
  )
}

function ApplyModal({ job, onClose, onDone }) {
  const { toast } = useApp()
  const [note, setNote] = useState(''), [busy, setBusy] = useState(''), [err, setErr] = useState(''), [lang, setLang] = useState('en')
  const draft = async () => { setBusy('ai'); setErr(''); try { const r = await post('/ai/cover-letter', { job_id: job.id, language: lang }); setNote(r.text) } catch (e: any) { setErr(e.message) } finally { setBusy('') } }
  const submit = async () => { setBusy('send'); setErr(''); try { await post('/applications', { job_id: job.id, cover_note: note }); toast('Application sent! Good luck 🍀', 'ok'); onDone() } catch (e: any) { setErr(e.message); setBusy('') } }
  return (
    <Modal title={`Apply to ${job.company}`} onClose={onClose} footer={<><Button variant="soft" onClick={onClose}>Cancel</Button><Button icon={Send} loading={busy === 'send'} onClick={submit}>Send application</Button></>}>
      <div className="stack">
        <p className="muted small">Your profile is shared with the recruiter. A short cover note helps you stand out.</p>
        <ErrorBox>{err}</ErrorBox>
        <div className="row wrap"><Button variant="ghost" size="sm" icon={Sparkles} loading={busy === 'ai'} onClick={draft}>Write with AI</Button><Chips options={[['en', 'English'], ['fr', 'Français']]} value={lang} onChange={setLang} /></div>
        <Textarea rows={9} placeholder="Introduce yourself and explain why you fit this role…" value={note} onChange={(e) => setNote(e.target.value)} maxLength={3000} aria-label="Cover note" />
      </div>
    </Modal>
  )
}

export function Jobs({ param }) {
  const { toast, user, t } = useApp()
  const [f, setF] = useState({ q: '', type: '', level: '', remote: false, sort: user.role === 'job seeker' ? 'match' : 'recent' }), [q, setQ] = useState('')
  useEffect(() => { const id = setTimeout(() => setF((x) => ({ ...x, q })), 250); return () => clearTimeout(id) }, [q])
  const query = useMemo(() => new URLSearchParams({ q: f.q, type: f.type, level: f.level, sort: f.sort, ...(f.remote ? { remote: 'true' } : {}) }).toString(), [f])
  const state = useLoad(() => get<Job[]>('/jobs?' + query), [query])
  const [view, setView] = useState<'list' | 'map'>('list'), [city, setCity] = useState('')
  const cities = useLoad(() => get('/services/travel/meta'), [])
  const plain = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  const markers: MapMarker[] = useMemo(() => {
    const groups: Record<string, Job[]> = {}
    ;(state.data || []).forEach((j) => { (groups[plain(j.location)] ||= []).push(j) })
    return (cities.data?.cities || []).filter((c: any) => groups[plain(c.name)]).map((c: any) => ({ id: c.name, name: c.name, lat: c.lat, lon: c.lon, label: String(groups[plain(c.name)].length), sub: `${groups[plain(c.name)].length} open job(s)` }))
  }, [state.data, cities.data])
  const shown = (state.data || []).filter((j) => !city || plain(j.location) === plain(city))
  const toggle = async (j) => { try { j.saved ? await del(`/saved-jobs/${j.id}`) : await put(`/saved-jobs/${j.id}`); state.reload(true); toast(j.saved ? 'Removed from saved' : 'Saved ✔', 'ok') } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title={t('Find jobs')} sub={t('Real openings from companies hiring on Career Navigator.')} />
      <Card className="flat" style={{ marginBottom: 18 }}>
        <div className="stack-sm">
          <Input icon={Search} placeholder="Search title, company, skill or city" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search jobs" />
          <div className="row wrap between">
            <Chips options={[['', 'All types'], 'Full-time', 'Internship', 'Part-time', 'Contract']} value={f.type} onChange={(type) => setF({ ...f, type })} />
            <div className="row wrap">
              <label className="check"><input type="checkbox" checked={f.remote} onChange={(e) => setF({ ...f, remote: e.target.checked })} />Remote only</label>
              {user.role === 'job seeker' && <select className="select input sm" style={{ width: 170 }} value={f.sort} onChange={(e) => setF({ ...f, sort: e.target.value })} aria-label="Sort"><option value="match">Best match</option><option value="recent">Most recent</option></select>}
            </div>
          </div>
        </div>
      </Card>
      <div className="row between" style={{ marginBottom: 14 }}><span className="small muted">{state.data ? `${shown.length} job${shown.length === 1 ? '' : 's'}${city ? ` in ${city}` : ''}` : ''}</span>
        <div className="tabs"><button className={`tab ${view === 'list' ? 'on' : ''}`} onClick={() => setView('list')}><List size={16} />List</button><button className={`tab ${view === 'map' ? 'on' : ''}`} onClick={() => setView('map')}><MapIcon size={16} />Map</button></div></div>
      {view === 'map' && <div className="stack" style={{ marginBottom: 18 }}><MapSlot markers={markers} height={400} onMarkerClick={(m) => setCity(city === m.id ? '' : m.id)} />{city && <div className="row"><Badge tone="cyan">{city}</Badge><button className="link-btn small" onClick={() => setCity('')}>Show all cities</button></div>}<p className="xs faint">Remote jobs are not shown on the map.</p></div>}
      <LoadView state={state} empty={<Empty icon={Briefcase} title="No jobs match your filters">Try fewer filters or another keyword.</Empty>}>
        {() => <div className="grid auto">{shown.map((j) => <JobCard key={j.id} job={j} onOpen={(x) => go('jobs', x.id)} onSave={toggle} />)}</div>}
      </LoadView>
      {param && <JobDetail id={param} onClose={() => go('jobs')} onChanged={() => state.reload(true)} />}
    </>
  )
}
export { Jobs as default }

export function Saved({ param }) {
  const { toast } = useApp()
  const state = useLoad(() => get('/saved-jobs'), [])
  return (
    <>
      <PageHead title="Saved jobs" sub="Roles you want to come back to." />
      <LoadView state={state} empty={<Empty icon={Bookmark} title="Nothing saved yet"><Button size="sm" onClick={() => go('jobs')}>Browse jobs</Button></Empty>}>
        {(jobs) => <div className="grid auto">{jobs.map((j) => <JobCard key={j.id} job={j} onOpen={(x) => go('saved', x.id)} onSave={async (x) => { await del(`/saved-jobs/${x.id}`); toast('Removed'); state.reload(true) }} />)}</div>}
      </LoadView>
      {param && <JobDetail id={param} onClose={() => go('saved')} onChanged={() => state.reload(true)} />}
    </>
  )
}

export function Applications() {
  const { toast } = useApp()
  const state = useLoad(() => get('/applications'), [])
  const [confirm, setConfirm] = useState<any>(null), [open, setOpen] = useState<any>(null)
  return (
    <>
      <PageHead title="My applications" sub="Track every application from sent to offer." />
      <LoadView state={state} empty={<Empty icon={ClipboardList} title="No applications yet"><Button size="sm" onClick={() => go('jobs')}>Find a job</Button></Empty>}>
        {(apps) => <div className="stack">{apps.map((a) => (
          <Card key={a.id}>
            <div className="row" style={{ alignItems: 'flex-start' }}>
              <div className="logo-sq">{a.company[0]}</div>
              <div className="grow"><h4>{a.job_title}</h4><div className="small muted">{a.company} · applied {ago(a.created_at)}</div></div>
              <StatusBadge status={a.status} />
            </div>
            <Timeline status={a.status} />
            <div className="row wrap" style={{ justifyContent: 'flex-end', marginTop: 8 }}>
              {a.job && <Button size="sm" variant="soft" onClick={() => setOpen(a.job.id)}>View job</Button>}
              {!['Hired', 'Offer'].includes(a.status) && <Button size="sm" variant="danger" icon={Trash2} onClick={() => setConfirm(a)}>Withdraw</Button>}
            </div>
          </Card>))}</div>}
      </LoadView>
      {open && <JobDetail id={open} onClose={() => setOpen(null)} onChanged={() => state.reload(true)} />}
      {confirm && <Confirm danger title="Withdraw application?" text={`You'll no longer be considered for ${confirm.job_title} at ${confirm.company}.`} yes="Withdraw" onNo={() => setConfirm(null)}
        onYes={async () => { try { await del(`/applications/${confirm.id}`); toast('Application withdrawn'); state.reload(true) } catch (e: any) { toast(e.message, 'bad') } setConfirm(null) }} />}
    </>
  )
}
