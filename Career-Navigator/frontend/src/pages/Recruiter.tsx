import React, { useEffect, useRef, useState } from 'react'
import { Sparkles, Briefcase, Download, Eye, ListChecks, MessageCircle, Pencil, Plus, ScanSearch, Search, Trash2, Upload, UserSearch, Users, Lock, Unlock, FileText } from 'lucide-react'
import { ago, api, del, download, get, money, patch, post, put } from '../api'
import { go, useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Avatar, Badge, Button, Card, Chips, Confirm, Empty, ErrorBox, Input, LoadView, MatchBadge, Modal, PageHead, Select, Switch, TagInput, Tags, Textarea } from '../components/ui'
import { StatusBadge } from './Jobs'

const STATUSES = ['Under review', 'Shortlisted', 'Interview', 'Offer', 'Hired', 'Not selected']
const BLANK = { title: '', company: '', location: 'Yaoundé', remote: false, type: 'Full-time', level: 'Junior', salary_min: '', salary_max: '', min_years: 0, education: 'any', skills: [], nice_skills: [], summary: '', description: '', responsibilities: [], requirements: [], deadline: '' }

export function Postings() {
  const { user, toast } = useApp()
  const state = useLoad(() => get('/my/jobs'), [])
  const [edit, setEdit] = useState<any>(null), [confirm, setConfirm] = useState<any>(null)
  const toggle = async (j) => { try { await patch(`/jobs/${j.id}/status`, { status: j.status === 'open' ? 'closed' : 'open' }); state.reload(true) } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="Job postings" sub="Create roles, publish them and manage applications."><Button icon={Plus} onClick={() => setEdit({ ...BLANK, company: user.profile.company || '' })}>New job</Button></PageHead>
      <LoadView state={state} empty={<Empty icon={Briefcase} title="No jobs posted yet"><Button size="sm" onClick={() => setEdit({ ...BLANK, company: user.profile.company || '' })}>Post your first job</Button></Empty>}>
        {(jobs) => <div className="stack">{jobs.map((j) => (
          <Card key={j.id}><div className="row wrap" style={{ alignItems: 'flex-start' }}>
            <div className="logo-sq">{j.company[0]}</div>
            <div className="grow"><h4>{j.title}</h4><div className="small muted">{j.location} · {j.type} · {j.level} · posted {ago(j.created_at)}</div><div className="row wrap" style={{ marginTop: 8, gap: 6 }}><Badge tone={j.status === 'open' ? 'ok' : 'bad'}>{j.status}</Badge><Badge tone="cyan" icon={Users}>{j.applicants} applicants</Badge>{(Object.entries(j.by_status) as [string, any][]).map(([k, v]) => <Badge key={k}>{k}: {v}</Badge>)}</div></div>
            <div className="row wrap"><Button size="sm" variant="soft" icon={ListChecks} onClick={() => go('applicants', j.id)}>Applicants</Button><Button size="sm" variant="soft" icon={Pencil} onClick={() => setEdit(j)}>Edit</Button>
              <Button size="sm" variant="soft" icon={j.status === 'open' ? Lock : Unlock} onClick={() => toggle(j)}>{j.status === 'open' ? 'Close' : 'Reopen'}</Button><Button size="sm" variant="danger" icon={Trash2} onClick={() => setConfirm(j)} aria-label="Delete job" /></div>
          </div></Card>))}</div>}
      </LoadView>
      {edit && <JobForm job={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); state.reload(true); toast('Job saved', 'ok') }} />}
      {confirm && <Confirm danger title="Delete this job?" text={`“${confirm.title}” and its ${confirm.applicants} application(s) will be closed. Applicants are notified.`} yes="Delete" onNo={() => setConfirm(null)} onYes={async () => { await del(`/jobs/${confirm.id}`).catch((e) => toast(e.message, 'bad')); setConfirm(null); state.reload(true) }} />}
    </>
  )
}

function JobForm({ job, onClose, onSaved }) {
  const [f, setF] = useState({ ...job, responsibilities: job.responsibilities || [], requirements: job.requirements || [] }), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const [writing, setWriting] = useState(false)
  const write = async () => { setWriting(true); setErr(''); try { const r = await post('/jobs/generate-description', { title: f.title, skills: f.skills, level: f.level, type: f.type, company: f.company }); setF({ ...f, summary: r.summary, description: r.description, responsibilities: r.responsibilities, requirements: r.requirements }) } catch (e: any) { setErr(e.message) } finally { setWriting(false) } }
  const save = async () => { setBusy(true); setErr(''); try { f.id ? await put(`/jobs/${f.id}`, f) : await post('/jobs', f); onSaved() } catch (e: any) { setErr(e.message); setBusy(false) } }
  return (
    <Modal wide title={f.id ? 'Edit job' : 'New job'} onClose={onClose} footer={<><Button variant="soft" onClick={onClose}>Cancel</Button><Button loading={busy} onClick={save}>{f.id ? 'Save changes' : 'Publish job'}</Button></>}>
      <div className="stack"><ErrorBox>{err}</ErrorBox>
        <div className="form-grid">
          <Input label="Job title" value={f.title} onChange={set('title')} /><Input label="Company" value={f.company} onChange={set('company')} />
          <Input label="Location" value={f.location} onChange={set('location')} /><Select label="Type" value={f.type} onChange={set('type')} options={['Full-time', 'Part-time', 'Internship', 'Contract', 'Freelance']} />
          <Select label="Level" value={f.level} onChange={set('level')} options={['Intern', 'Junior', 'Mid-level', 'Senior', 'Lead']} /><Select label="Minimum education" value={f.education} onChange={set('education')} options={[{ value: 'any', label: 'Any' }, { value: 'bachelor', label: 'Bachelor' }, { value: 'master', label: 'Master' }]} />
          <Input label="Salary min (XAF / month)" type="number" min="0" value={f.salary_min} onChange={set('salary_min')} /><Input label="Salary max (XAF / month)" type="number" min="0" value={f.salary_max} onChange={set('salary_max')} />
          <Input label="Minimum years of experience" type="number" min="0" max="40" value={f.min_years} onChange={set('min_years')} /><Input label="Application deadline" type="date" value={f.deadline} onChange={set('deadline')} />
          <label className="check full"><input type="checkbox" checked={!!f.remote} onChange={set('remote')} />Remote friendly</label>
          <div className="field full"><label>Required skills (use standard names like Python, SQL, React so AI matching works)</label><TagInput value={f.skills} onChange={(skills) => setF({ ...f, skills })} /></div>
          <div className="field full"><label>Nice-to-have skills</label><TagInput value={f.nice_skills || []} onChange={(nice_skills) => setF({ ...f, nice_skills })} /></div>
          <div className="full row between"><span className="label">Description</span><Button type="button" size="sm" variant="ghost" icon={Sparkles} loading={writing} disabled={f.title.trim().length < 3} onClick={write}>Write with AI</Button></div><Textarea className="full" rows={5} value={f.description} onChange={set('description')} aria-label="Description" />
          <div className="field full"><label>Responsibilities</label><TagInput value={f.responsibilities} onChange={(responsibilities) => setF({ ...f, responsibilities })} placeholder="Type a responsibility and press Enter" /></div>
        </div></div>
    </Modal>
  )
}

export function Applicants({ param }) {
  const { toast } = useApp()
  const [job, setJob] = useState(param || ''), [status, setStatus] = useState(''), [view, setView] = useState<any>(null)
  const jobs = useLoad(() => get('/my/jobs'), [])
  const state = useLoad(() => get(`/applications?job_id=${job}&status=${encodeURIComponent(status)}`), [job, status])
  const setSt = async (a, s) => { try { await patch(`/applications/${a.id}`, { status: s }); toast(`Marked ${s}`, 'ok'); state.reload(true) } catch (e: any) { toast(e.message, 'bad') } }
  const message = async (uid) => { try { const t = await post('/threads', { user_id: uid }); go('messages', t.id) } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="Applicants" sub="Review, shortlist and contact candidates." />
      <Card className="flat pad-sm" style={{ marginBottom: 18 }}><div className="grid c2"><Select label="Job" value={job} onChange={(e) => setJob(e.target.value)} options={[{ value: '', label: 'All jobs' }, ...(jobs.data || []).map((j) => ({ value: j.id, label: `${j.title} (${j.applicants})` }))]} /><Select label="Status" value={status} onChange={(e) => setStatus(e.target.value)} options={[{ value: '', label: 'Any status' }, 'Application sent', ...STATUSES]} /></div></Card>
      <LoadView state={state} empty={<Empty icon={Users} title="No applicants match" />}>
        {(apps) => <div className="stack">{apps.map((a) => (
          <Card key={a.id}><div className="row wrap" style={{ alignItems: 'flex-start' }}>
            <Avatar user={a.applicant} size="lg" /><div className="grow stack-sm"><div className="row wrap" style={{ gap: 10 }}><h4>{a.candidate_name}</h4><StatusBadge status={a.status} />{a.applicant && <MatchBadge score={a.applicant.match.score} />}</div>
              <div className="small muted">{a.applicant?.headline} · applied to <b>{a.job_title}</b> · {ago(a.created_at)}</div>
              {a.applicant && <Tags items={a.applicant.skills} have={a.applicant.match.matched} verified={a.applicant.verified_skills || []} limit={8} />}{a.cover_note && <p className="small muted" style={{ whiteSpace: 'pre-line' }}>“{a.cover_note.slice(0, 260)}{a.cover_note.length > 260 ? '…' : ''}”</p>}
              <div className="row wrap"><select className="select input sm" style={{ width: 190 }} aria-label="Change status" value={a.status} onChange={(e) => setSt(a, e.target.value)}>{['Application sent', ...STATUSES].map((s) => <option key={s} disabled={s === 'Application sent'}>{s}</option>)}</select>
                <Button size="sm" variant="soft" icon={Eye} onClick={() => setView(a.user_id)}>Profile</Button><Button size="sm" icon={MessageCircle} onClick={() => message(a.user_id)}>Message</Button></div></div>
          </div></Card>))}</div>}
      </LoadView>
      {view && <CandidateModal id={view} onClose={() => setView(null)} onMessage={message} />}
    </>
  )
}

function CandidateModal({ id, onClose, onMessage }) {
  const state = useLoad(() => get(`/applicants/${id}`), [id])
  const c = state.data
  return (
    <Modal wide title="Candidate profile" onClose={onClose} footer={c && <Button icon={MessageCircle} onClick={() => onMessage(c.id)}>Message</Button>}>
      {state.error ? <ErrorBox>{state.error}</ErrorBox> : !c ? <div className="loading"><div className="spinner" /></div> : (
        <div className="stack">
          <div className="row"><Avatar user={c} size="lg" /><div className="grow"><h3>{c.name}</h3><div className="muted">{c.headline}</div><div className="small faint">{c.location}{c.email && ` · ${c.email}`}{c.phone && ` · ${c.phone}`}</div></div></div>
          {c.about && <p className="muted">{c.about}</p>}
          <div><h4 style={{ marginBottom: 8 }}>Skills</h4><Tags items={c.skills} verified={c.verified_skills || []} /></div>
          {c.experience?.length > 0 && <div><h4 style={{ marginBottom: 8 }}>Experience</h4>{c.experience.map((e) => <div key={e.id} style={{ marginBottom: 10 }}><b>{e.title}</b> — {e.company} <span className="muted small">{e.start}–{e.end}</span><div className="small muted" style={{ whiteSpace: 'pre-line' }}>{e.description}</div></div>)}</div>}
          {c.education?.length > 0 && <div><h4 style={{ marginBottom: 8 }}>Education</h4>{c.education.map((e) => <div key={e.id}><b>{e.degree} {e.field}</b> — {e.school} <span className="muted small">{e.start}–{e.end}</span></div>)}</div>}
          {c.projects?.length > 0 && <div><h4 style={{ marginBottom: 8 }}>Projects</h4>{c.projects.map((p) => <div key={p.id}><b>{p.title}</b> <span className="muted small">{p.description}</span></div>)}</div>}
        </div>
      )}
    </Modal>
  )
}

export function Talent() {
  const { toast } = useApp()
  const [q, setQ] = useState(''), [skill, setSkill] = useState(''), [job, setJob] = useState(''), [query, setQuery] = useState({ q: '', skill: '', job: '' })
  useEffect(() => { const id = setTimeout(() => setQuery({ q, skill, job }), 300); return () => clearTimeout(id) }, [q, skill, job])
  const jobs = useLoad(() => get('/my/jobs'), [])
  const state = useLoad(() => get(`/recruiter/talent?q=${encodeURIComponent(query.q)}&skill=${encodeURIComponent(query.skill)}&job_id=${query.job}`), [query])
  const [view, setView] = useState<any>(null)
  const message = async (uid) => { try { const t = await post('/threads', { user_id: uid }); go('messages', t.id) } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="Talent search" sub="Find candidates who opted in to be discovered." />
      <Card className="flat pad-sm" style={{ marginBottom: 18 }}><div className="grid c3"><Input icon={Search} placeholder="Name, title or keyword" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search talent" /><Input placeholder="Required skills (comma separated)" value={skill} onChange={(e) => setSkill(e.target.value)} aria-label="Skills" /><Select value={job} onChange={(e) => setJob(e.target.value)} aria-label="Rank for job" options={[{ value: '', label: 'Rank for job (optional)' }, ...(jobs.data || []).map((j) => ({ value: j.id, label: j.title }))]} /></div></Card>
      <LoadView state={state} empty={<Empty icon={UserSearch} title="No candidates found" />}>
        {(items) => <div className="grid auto">{items.map((c) => (
          <Card key={c.id}><div className="stack-sm"><div className="row"><Avatar user={c} size="lg" /><div className="grow"><h4>{c.name}</h4><div className="small muted">{c.headline}</div><div className="xs faint">{c.location} · {c.years} yrs · {c.education_level}</div></div>{c.match && <MatchBadge score={c.match.score} />}</div>
            <Tags items={c.skills} have={c.match?.matched || []} verified={c.verified_skills || []} limit={7} /><div className="row"><Button size="sm" variant="soft" icon={Eye} onClick={() => setView(c.id)}>Profile</Button><Button size="sm" icon={MessageCircle} onClick={() => message(c.id)}>Message</Button></div></div></Card>))}</div>}
      </LoadView>
      {view && <CandidateModal id={view} onClose={() => setView(null)} onMessage={message} />}
    </>
  )
}

export function Ranking() {
  const { toast } = useApp()
  const jobs = useLoad(() => get('/my/jobs'), [])
  const [job, setJob] = useState(''), [custom, setCustom] = useState<{ title: string; must: string[]; nice: string[]; min_years: number | string }>({ title: '', must: [], nice: [], min_years: 0 }), [files, setFiles] = useState<File[]>([]), [applicants, setApplicants] = useState(true), [res, setRes] = useState<any>(null), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  const input = useRef<any>(null)
  const run = async () => {
    setBusy(true); setErr(''); setRes(null)
    const form = new FormData()
    if (job) { form.append('job_id', job); form.append('include_applicants', String(applicants)) } else { form.append('title', custom.title); form.append('must', custom.must.join(',')); form.append('nice', custom.nice.join(',')); form.append('min_years', String(custom.min_years || 0)) }
    files.forEach((f) => form.append('files', f))
    try { setRes(await api('/recruiter/rank', { method: 'POST', form })) } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  const pct = (s) => Math.round(s <= 1 ? s * 100 : s)
  return (
    <>
      <PageHead title="CV ranking" sub="Upload CVs and let the AI rank them with a transparent explanation for every score." />
      <div className="split">
        <Card title="Set up the ranking" icon={ScanSearch}><div className="stack">
          <Select label="Rank against" value={job} onChange={(e) => setJob(e.target.value)} options={[{ value: '', label: 'Custom criteria…' }, ...(jobs.data || []).map((j) => ({ value: j.id, label: j.title }))]} />
          {job ? <Switch label="Include platform applicants" hint="Their profiles are scored together with your uploads" checked={applicants} onChange={(e) => setApplicants(e.target.checked)} /> : (
            <><Input label="Role title" value={custom.title} onChange={(e) => setCustom({ ...custom, title: e.target.value })} /><div className="field"><label>Must-have skills</label><TagInput value={custom.must} onChange={(must) => setCustom({ ...custom, must })} /></div><div className="field"><label>Nice-to-have skills</label><TagInput value={custom.nice} onChange={(nice) => setCustom({ ...custom, nice })} /></div><Input label="Minimum years" type="number" min="0" value={custom.min_years} onChange={(e) => setCustom({ ...custom, min_years: e.target.value })} /></>)}
          <div className="drop" role="button" tabIndex={0} onClick={() => input.current.click()} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); setFiles([...files, ...e.dataTransfer.files]) }}><Upload size={26} /><b>Upload CVs</b><span className="small">PDF, Word, text or scanned images · up to 30 files</span>
            <input ref={input} hidden type="file" multiple accept=".pdf,.doc,.docx,.odt,.txt,image/png,image/jpeg" onChange={(e) => { setFiles([...files, ...Array.from(e.target.files || [])]); e.target.value = '' }} /></div>
          {files.length > 0 && <div className="tags">{files.map((f, i) => <span className="tag" key={i}><FileText size={13} />{f.name}<button type="button" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((_, j) => j !== i))}>×</button></span>)}</div>}
          <ErrorBox>{err}</ErrorBox><Button icon={ScanSearch} loading={busy} onClick={run}>Rank candidates</Button></div></Card>
        <Card title="Results" icon={ListChecks} action={res && <div className="row"><Button size="sm" variant="soft" icon={Download} onClick={() => download('/recruiter/rank/report', { ranking: res, format: 'pdf' }).catch((e) => toast(e.message, 'bad'))}>PDF</Button><Button size="sm" variant="soft" icon={Download} onClick={() => download('/recruiter/rank/report', { ranking: res, format: 'csv' }).catch((e) => toast(e.message, 'bad'))}>CSV</Button></div>}>
          {!res ? <Empty icon={ScanSearch} title="No ranking yet">Rankings use skills, experience and education — never names, photos or gender.</Empty> : (
            <div className="stack-sm">{res.notice && <div className="notice small">{res.notice}</div>}{res.ranking.map((r, i) => (
              <div key={r.id} className="item" style={{ alignItems: 'flex-start' }}><span className="step-num">{i + 1}</span>
                <div className="grow"><div className="row between"><b>{r.contact?.name || r.filename}</b><Badge tone={r.tier === 'filtered' ? 'bad' : i === 0 ? 'ok' : 'cyan'}>{pct(r.score)} · {r.level}</Badge></div>
                  <div className="xs faint">{r.filename}</div><ul className="small muted" style={{ margin: '6px 0 0', paddingLeft: 18 }}>{r.reasons.slice(0, 5).map((x) => <li key={x}>{x}</li>)}</ul>
                  {r.user_id && <div style={{ marginTop: 8 }}><Button size="sm" variant="soft" onClick={() => go('talent')}>Platform applicant</Button></div>}</div></div>))}</div>
          )}
        </Card>
      </div>
    </>
  )
}
