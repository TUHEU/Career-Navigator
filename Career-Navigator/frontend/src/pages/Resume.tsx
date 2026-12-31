import React, { useEffect, useMemo, useState } from 'react'
import { Palette, Download, FilePlus2, FileText, Plus, Save, Sparkles, Trash2, Wand2, Gauge, Target } from 'lucide-react'
import { download, get, post, del } from '../api'
import { go } from '../hooks'
import { useApp } from '../ctx'
import type { ResumeData } from '../types'
import { Badge, Button, Card, Chips, Confirm, Empty, ErrorBox, Input, Loading, PageHead, Progress, Select, Switch, TagInput, Textarea, Ring } from '../components/ui'

export interface TemplateSpec { id: string; name: string; layout: 'single' | 'sidebar' | 'banner' | 'centered' | 'sidebar-light' | 'timeline'; accent: string; font: 'sans' | 'serif' | 'mono'; best_for: string; photo: boolean }
export interface CvStyle { accent?: string | null; font?: 'sans' | 'serif' | 'mono' | null; photo?: boolean }
const FONT_CSS = { sans: "'Segoe UI', Arial, sans-serif", serif: "Georgia, 'Times New Roman', serif", mono: "'Courier New', monospace" }
const FALLBACK: TemplateSpec = { id: 'classic', name: 'Classic', layout: 'single', accent: '#1f2937', font: 'serif', best_for: '', photo: false }
const SWATCHES = ['#0891b2', '#1d4ed8', '#7c3aed', '#be123c', '#0f766e', '#9a6b2f', '#111111', '#ea580c']
const blankExp = () => ({ title: '', company: '', location: '', start: '', end: '', current: false, bullets: [] })
const blankEdu = () => ({ school: '', degree: '', field: '', start: '', end: '', details: '' })
const period = (e: any) => [e.start, e.current ? 'Present' : e.end].filter(Boolean).join(' – ')

/** On-screen CV. Mirrors the PDF layouts produced by the server (single, centered, banner, sidebar, sidebar-light, timeline). */
export function Paper({ d, spec, style = {}, photo }: { d: ResumeData & { photo?: string }; spec: TemplateSpec; style?: CvStyle; photo?: string }) {
  const accent = style.accent || spec.accent, font = style.font || spec.font, layout = spec.layout
  const contact = [d.email, d.phone, d.location].filter(Boolean).join('  ·  ')
  const links = Object.values(d.links || {}).filter(Boolean) as string[]
  const pic = photo ? <img className="cv-photo" src={photo} alt="" /> : null
  const exp = (timeline: boolean) => (d.experience || []).map((e, i) => timeline
    ? <div className="cv-tl" key={i}><div className="cv-tl-when">{period(e)}</div><div><b>{e.title}</b>{e.company && ` — ${e.company}`}<ul>{(e.bullets || []).map((b, j) => <li key={j}>{b}</li>)}</ul></div></div>
    : <div key={i}><b>{e.title}</b>{e.company && ` — ${e.company}`} <span className="sub">{period(e) && `· ${period(e)}`}</span><ul>{(e.bullets || []).map((b, j) => <li key={j}>{b}</li>)}</ul></div>)
  const Main = (
    <>
      {d.summary && <><h5>Profile</h5><p>{d.summary}</p></>}
      {d.experience?.length > 0 && <><h5>Experience</h5>{exp(layout === 'timeline')}</>}
      {d.education?.length > 0 && <><h5>Education</h5>{d.education.map((e, i) => <div key={i} style={{ marginBottom: 5 }}><b>{[e.degree, e.field].filter(Boolean).join(' ')}</b>{e.school && ` — ${e.school}`} <span className="sub">{period(e) && `· ${period(e)}`}</span>{e.details && <div className="sub">{e.details}</div>}</div>)}</>}
      {d.projects?.length > 0 && <><h5>Projects</h5>{d.projects.map((p, i) => <div key={i}><b>{p.title}</b>{p.description && ` — ${p.description}`}</div>)}</>}
    </>
  )
  const Tail = (
    <>
      {d.skills?.length > 0 && <><h5>Skills</h5><p>{d.skills.join(', ')}</p></>}
      {d.languages?.length > 0 && <><h5>Languages</h5><p>{d.languages.map((l) => `${l.name} (${l.level})`).join(', ')}</p></>}
      {d.certifications?.length > 0 && <><h5>Certifications</h5><ul>{d.certifications.map((c) => <li key={c}>{c}</li>)}</ul></>}
    </>
  )
  const css = { '--acc': accent, fontFamily: FONT_CSS[font] } as React.CSSProperties
  if (layout === 'sidebar' || layout === 'sidebar-light') {
    const dark = layout === 'sidebar'
    return (
      <div className={`paper side ${dark ? 'dark' : 'light'}`} style={css}>
        <aside>{pic}{dark && <><h1>{d.name}</h1><div style={{ fontSize: 12, opacity: .9 }}>{d.headline}</div></>}
          <h5>Contact</h5>{[d.email, d.phone, d.location, ...links].filter(Boolean).map((x) => <div key={x} style={{ wordBreak: 'break-all' }}>{x}</div>)}
          {d.skills?.length > 0 && <><h5>Skills</h5>{d.skills.map((s) => <div key={s}>• {s}</div>)}</>}
          {d.languages?.length > 0 && <><h5>Languages</h5>{d.languages.map((l) => <div key={l.name}>{l.name} — {l.level}</div>)}</>}
          {d.certifications?.length > 0 && <><h5>Certifications</h5>{d.certifications.map((c) => <div key={c}>• {c}</div>)}</>}</aside>
        <main>{!dark && <><h1>{d.name}</h1><div className="sub" style={{ fontSize: 13 }}>{d.headline}</div><hr className="cv-rule" /></>}{Main}</main>
      </div>
    )
  }
  if (layout === 'banner') return (
    <div className="paper" style={{ ...css, padding: 0 }}>
      <div className="cv-banner"><div><h1>{d.name}</h1><div>{d.headline}</div><div className="cv-small">{contact}{links.length > 0 && <><br />{links.join('  ·  ')}</>}</div></div>{pic}</div>
      <div style={{ padding: '6px 30px 26px' }}>{Main}{Tail}</div>
    </div>
  )
  const centered = layout === 'centered'
  return (
    <div className="paper" style={css}>
      <div className={centered ? 'cv-head centered' : 'cv-head'}><div><h1>{d.name}</h1><div className="sub" style={{ fontSize: 14 }}>{d.headline}</div><div className="sub">{contact}</div>{links.length > 0 && <div className="sub">{links.join('  ·  ')}</div>}</div>{!centered && pic}</div>
      <hr className={centered ? 'cv-rule short' : 'cv-rule'} />
      {Main}{Tail}
    </div>
  )
}

export default function Resume() {
  const { toast, user } = useApp()
  const [list, setList] = useState<any>(null), [jobs, setJobs] = useState<any[]>([]), [cur, setCur] = useState<any>(null) // Resume being edited (null until loaded) {id,title,template,job_id,data}
  const [ats, setAts] = useState<any>(null), [busy, setBusy] = useState(''), [err, setErr] = useState(''), [lang, setLang] = useState('en'), [confirm, setConfirm] = useState<any>(null), [dirty, setDirty] = useState(false)

  const [tpls, setTpls] = useState<TemplateSpec[]>([])
  useEffect(() => { get('/resumes/templates').then((r) => setTpls(r.templates)).catch(() => {}) }, [])
  const loadList = () => get('/resumes').then(setList)
  useEffect(() => { loadList().catch((e) => setErr(e.message)); get('/jobs?sort=match').then(setJobs).catch(() => {}) }, [])
  useEffect(() => { if (list && !cur) { list.length ? open(list[0]) : generate({ fresh: true }) } }, [list]) // eslint-disable-line

  const open = (r: any) => { setCur({ id: r.id, title: r.title, template: r.template, style: r.style || {}, job_id: r.job_id || '', data: r.data }); setDirty(false); setAts(null) }
  const edit = (patch) => { setCur((c) => ({ ...c, ...patch })); setDirty(true) }
  const editData = (patch) => { setCur((c) => ({ ...c, data: { ...c.data, ...patch } })); setDirty(true) }

  async function generate({ fresh }: { fresh?: boolean } = {}) {
    setBusy('gen'); setErr('')
    try {
      const r = await post('/resumes/generate', { job_id: cur?.job_id || undefined, language: lang })
      setCur((c) => ({ id: fresh ? undefined : c?.id, title: c?.title || 'My CV', template: c?.template || 'modern', style: c?.style || {}, job_id: c?.job_id || '', data: r.data })); setAts(r.ats); setDirty(true)
      toast(r.source === 'career-engine' ? 'CV drafted from your profile ✨' : `CV polished by ${r.source} ✨`, 'ok')
    } catch (e: any) { setErr(e.message) } finally { setBusy('') }
  }
  const save = async () => {
    setBusy('save'); setErr('')
    try { const r = await post('/resumes', { id: cur.id, title: cur.title, template: cur.template, style: cur.style, data: cur.data, job_id: cur.job_id || null }); setCur((c) => ({ ...c, id: r.id })); setDirty(false); await loadList(); toast('CV saved', 'ok') }
    catch (e: any) { setErr(e.message) } finally { setBusy('') }
  }
  const check = async () => { setBusy('ats'); try { setAts(await post('/resumes/ats', { data: cur.data, job_id: cur.job_id || undefined })) } catch (e: any) { setErr(e.message) } finally { setBusy('') } }
  const exportAs = async (format) => { setBusy('dl' + format); try { await download('/resumes/export', { data: { ...cur.data, photo: cur.style?.photo ? user.profile.picture : undefined }, template: cur.template, accent: cur.style?.accent || undefined, font: cur.style?.font || undefined, photo: !!(cur.style?.photo && user.profile.picture), format }, `CV.${format}`) } catch (e: any) { toast(e.message, 'bad') } finally { setBusy('') } }
  const improve = async (kind, text, apply) => {
    setBusy('imp' + kind)
    try { const r = await post('/ai/improve', { text, kind, language: lang }); apply(r.text); toast('Improved ✨', 'ok') } catch (e: any) { toast(e.message, 'bad') } finally { setBusy('') }
  }

  if (!list || !cur) return <Loading />
  const d: ResumeData = cur.data
  const spec: TemplateSpec = tpls.find((t) => t.id === cur.template) || FALLBACK
  const upd = (key, i, patch) => editData({ [key]: d[key].map((x, j) => (j === i ? { ...x, ...patch } : x)) })
  const profileEmpty = !user.profile.skills?.length && !user.profile.experience?.length

  return (
    <>
      <PageHead title="CV Builder" sub="Generate a tailored CV from your profile with AI, edit it live and download it.">
        <Button variant="soft" icon={FilePlus2} onClick={() => { setCur(null); generate({ fresh: true }) }}>New CV</Button>
        <Button variant="soft" icon={Save} loading={busy === 'save'} onClick={save}>{dirty ? 'Save' : 'Saved'}</Button>
        <Button icon={Download} loading={busy === 'dlpdf'} onClick={() => exportAs('pdf')}>PDF</Button>
        <Button variant="ghost" loading={busy === 'dldocx'} onClick={() => exportAs('docx')}>Word</Button>
      </PageHead>
      {profileEmpty && <div className="notice warn" style={{ marginBottom: 16 }}>Your profile is nearly empty, so the AI has little to work with. <button className="link-btn" onClick={() => go('profile')}>Complete your profile</button> for a much better CV.</div>}
      <ErrorBox>{err}</ErrorBox>
      {list.length > 0 && <div className="row wrap" style={{ margin: '0 0 16px' }}>{list.map((r) => <button key={r.id} className={`chip ${cur.id === r.id ? 'on' : ''}`} onClick={() => open(r)}>{r.title}</button>)}</div>}

      <Card className="flat pad-sm" style={{ marginBottom: 18 }}>
        <div className="grid c4" style={{ alignItems: 'end' }}>
          <Input label="CV name" value={cur.title} onChange={(e) => edit({ title: e.target.value })} />
          <Select label="Tailor to a job (optional)" value={cur.job_id} onChange={(e) => edit({ job_id: e.target.value })} options={[{ value: '', label: 'General CV' }, ...jobs.slice(0, 40).map((j) => ({ value: j.id, label: `${j.title} — ${j.company}` }))]} />
          <div className="field"><label>Language</label><Chips options={[['en', 'English'], ['fr', 'Français']]} value={lang} onChange={setLang} /></div>
          <Button icon={Sparkles} loading={busy === 'gen'} onClick={() => generate()}>Generate with AI</Button>
        </div>
      </Card>

      <Card title="Choose your template" icon={Palette} className="flat" style={{ marginBottom: 18 }}>
        <div className="tpl-gallery" role="listbox" aria-label="CV templates">{tpls.map((t) => (
          <button key={t.id} role="option" aria-selected={cur.template === t.id} className={`tpl-card ${cur.template === t.id ? 'on' : ''}`} onClick={() => edit({ template: t.id })}>
            <div className="tpl-thumb"><div className="tpl-scale"><Paper d={d} spec={t} style={{ accent: cur.style?.accent && cur.template === t.id ? cur.style.accent : null }} photo={t.photo && cur.style?.photo ? user.profile.picture : undefined} /></div></div>
            <b>{t.name}</b><span>{t.best_for}</span>
          </button>))}</div>
        <div className="grid c3" style={{ marginTop: 16 }}>
          <div className="field"><label>Accent colour</label><div className="swatches">{SWATCHES.map((c) => <button key={c} type="button" className={`swatch ${(cur.style?.accent || spec.accent) === c ? 'on' : ''}`} style={{ background: c }} aria-label={`Colour ${c}`} onClick={() => edit({ style: { ...cur.style, accent: c } })} />)}<input type="color" aria-label="Custom colour" value={cur.style?.accent || spec.accent} onChange={(e) => edit({ style: { ...cur.style, accent: e.target.value } })} /></div></div>
          <div className="field"><label>Font</label><Chips options={[['sans', 'Modern'], ['serif', 'Classic'], ['mono', 'Tech']]} value={(cur.style?.font || spec.font) as 'sans' | 'serif' | 'mono'} onChange={(f) => edit({ style: { ...cur.style, font: f } })} /></div>
          <div className="field"><label>Photo</label>{user.profile.picture ? <Switch label="Show my profile photo" checked={!!cur.style?.photo} onChange={(e) => edit({ style: { ...cur.style, photo: e.target.checked } })} /> : <span className="small muted">Add a profile photo in <button className="link-btn" onClick={() => go('profile')}>your profile</button> to use it on templates that support photos.</span>}</div>
        </div>
      </Card>
      <div className="resume-wrap">
        <div className="stack">
          {ats && (
            <Card title="ATS check" icon={Gauge}>
              <div className="row" style={{ gap: 18 }}><Ring value={ats.score} /><div className="grow small">{ats.score >= 80 ? 'Great — recruiters\' systems should read this CV well.' : 'Some quick wins will help your CV pass automated screening.'}</div></div>
              {ats.missing_keywords?.length > 0 && <div style={{ marginTop: 10 }}><span className="small muted">Missing keywords: </span><div className="tags" style={{ marginTop: 6 }}>{ats.missing_keywords.map((k) => <span className="tag miss" key={k}>{k}</span>)}</div></div>}
              {ats.tips.length > 0 && <ul className="small muted" style={{ margin: '10px 0 0', paddingLeft: 18 }}>{ats.tips.map((t) => <li key={t}>{t}</li>)}</ul>}
            </Card>
          )}
          <Card title="Contact & headline" icon={FileText} action={<Button size="sm" variant="ghost" icon={Target} loading={busy === 'ats'} onClick={check}>Check ATS</Button>}>
            <div className="form-grid">
              <Input label="Full name" value={d.name || ''} onChange={(e) => editData({ name: e.target.value })} /><Input label="Headline" value={d.headline || ''} onChange={(e) => editData({ headline: e.target.value })} />
              <Input label="Email" value={d.email || ''} onChange={(e) => editData({ email: e.target.value })} /><Input label="Phone" value={d.phone || ''} onChange={(e) => editData({ phone: e.target.value })} />
              <Input className="full" label="Location" value={d.location || ''} onChange={(e) => editData({ location: e.target.value })} />
            </div>
          </Card>
          <Card title="Summary" action={<Button size="sm" variant="ghost" icon={Wand2} loading={busy === 'impsummary'} onClick={() => improve('summary', d.summary || '', (t) => editData({ summary: t }))}>Improve</Button>}>
            <Textarea rows={4} value={d.summary || ''} onChange={(e) => editData({ summary: e.target.value })} aria-label="Summary" />
          </Card>
          <Card title="Skills"><TagInput value={d.skills || []} onChange={(skills) => editData({ skills })} placeholder="Add a skill" /></Card>
          <Card title="Experience" action={<Button size="sm" variant="soft" icon={Plus} onClick={() => editData({ experience: [...(d.experience || []), blankExp()] })}>Add</Button>}>
            <div className="stack">{(d.experience || []).map((e, i) => (
              <div className="editor-block" key={i}>
                <div className="form-grid"><Input label="Job title" value={e.title} onChange={(ev) => upd('experience', i, { title: ev.target.value })} /><Input label="Company" value={e.company} onChange={(ev) => upd('experience', i, { company: ev.target.value })} />
                  <Input label="Start" value={e.start} onChange={(ev) => upd('experience', i, { start: ev.target.value })} placeholder="2024" /><Input label="End" value={e.end} disabled={e.current} onChange={(ev) => upd('experience', i, { end: ev.target.value })} placeholder="2025" /></div>
                <label className="check"><input type="checkbox" checked={!!e.current} onChange={(ev) => upd('experience', i, { current: ev.target.checked })} />I currently work here</label>
                <Textarea label="Achievements (one per line)" rows={4} value={(e.bullets || []).join('\n')} onChange={(ev) => upd('experience', i, { bullets: ev.target.value.split('\n') })} />
                <div className="row between"><Button size="sm" variant="ghost" icon={Wand2} loading={busy === 'impbullets'} onClick={() => improve('bullets', (e.bullets || []).join('\n'), (t) => upd('experience', i, { bullets: t.split('\n') }))}>Strengthen bullets</Button>
                  <Button size="sm" variant="danger" icon={Trash2} onClick={() => editData({ experience: d.experience.filter((_, j) => j !== i) })}>Remove</Button></div>
              </div>))}{!(d.experience || []).length && <p className="muted small">No experience yet. Internships, volunteering and projects count!</p>}</div>
          </Card>
          <Card title="Education" action={<Button size="sm" variant="soft" icon={Plus} onClick={() => editData({ education: [...(d.education || []), blankEdu()] })}>Add</Button>}>
            <div className="stack">{(d.education || []).map((e, i) => (
              <div className="editor-block" key={i}><div className="form-grid"><Input label="School" value={e.school} onChange={(ev) => upd('education', i, { school: ev.target.value })} /><Input label="Degree" value={e.degree} onChange={(ev) => upd('education', i, { degree: ev.target.value })} />
                <Input label="Field" value={e.field} onChange={(ev) => upd('education', i, { field: ev.target.value })} /><div className="grid c2" style={{ gap: 8 }}><Input label="Start" value={e.start} onChange={(ev) => upd('education', i, { start: ev.target.value })} /><Input label="End" value={e.end} onChange={(ev) => upd('education', i, { end: ev.target.value })} /></div></div>
                <Button size="sm" variant="danger" icon={Trash2} onClick={() => editData({ education: d.education.filter((_, j) => j !== i) })}>Remove</Button></div>))}</div>
          </Card>
          <Card title="Languages & certifications">
            <div className="stack"><div className="field"><label>Certifications</label><TagInput value={d.certifications || []} onChange={(certifications) => editData({ certifications })} placeholder="Add a certification" /></div></div>
          </Card>
          <Card title="Saved CVs" action={cur.id && <Button size="sm" variant="danger" icon={Trash2} onClick={() => setConfirm(cur)}>Delete this CV</Button>}>
            <p className="small muted">{list.length} saved · {cur.id ? 'This CV is saved.' : 'Not saved yet — press Save.'} Download as <button className="link-btn" onClick={() => exportAs('docx')}>Word</button> or <button className="link-btn" onClick={() => exportAs('txt')}>plain text</button>.</p>
          </Card>
        </div>
        <div style={{ position: 'sticky', top: 90 }}><Paper d={d} spec={spec} style={cur.style} photo={spec.photo && cur.style?.photo ? user.profile.picture : undefined} /></div>
      </div>
      {confirm && <Confirm danger title="Delete this CV?" text={`“${confirm.title}” will be removed permanently.`} yes="Delete" onNo={() => setConfirm(null)}
        onYes={async () => { try { await del(`/resumes/${confirm.id}`); setCur(null); await loadList(); toast('CV deleted') } catch (e: any) { toast(e.message, 'bad') } setConfirm(null) }} />}
    </>
  )
}
