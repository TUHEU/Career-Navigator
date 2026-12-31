import React, { useRef, useState } from 'react'
import { BadgeCheck, Mic, Square, Volume2, BrainCircuit, Calendar, FileSearch, GraduationCap, Map, MessageSquare, Target, Upload, Wand2, Send, RefreshCw } from 'lucide-react'
import { get, post, api } from '../api'
import { go, useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Badge, Button, Card, Chips, ErrorBox, Input, LoadView, PageHead, Progress, Select, Tabs, TagInput, Tags, Textarea, Empty } from '../components/ui'

export default function Studio() {
  const { user } = useApp()
  const meta = useLoad(() => get('/career/meta'), [])
  const [tab, setTab] = useState('cv')
  const [skills, setSkills] = useState(user.profile?.skills || [])
  return (
    <>
      <PageHead title="Career Studio" sub="AI tools that read your CV, map your learning path and coach your interviews.">{meta.data?.ai && <Badge tone={meta.data.ai.online ? 'ok' : 'cyan'} icon={BrainCircuit}>{meta.data.ai.online ? `AI: ${meta.data.ai.provider}` : 'Built-in career engine'}</Badge>}</PageHead>
      <div style={{ marginBottom: 18 }}><Tabs value={tab} onChange={setTab} tabs={[['cv', 'CV analysis', FileSearch], ['path', 'Learning path', Map], ['plan', 'Study plan', Calendar], ['fit', 'Job fit', Target], ['interview', 'Interview coach', MessageSquare], ...(user.role === 'job seeker' ? [['verify', 'Verify skills', BadgeCheck] as [string, string, any]] : [])]} /></div>
      {tab !== 'cv' && tab !== 'interview' && tab !== 'verify' && (
        <Card className="flat pad-sm" style={{ marginBottom: 18 }}><div className="field"><label>Your skills {user.role === 'job seeker' && <button className="link-btn xs" onClick={() => go('profile')}>(edit in profile)</button>}</label><TagInput value={skills} onChange={setSkills} suggestions={meta.data?.skills.map((s) => s.name) || []} placeholder="Add a skill, e.g. Python" /></div></Card>
      )}
      {tab === 'cv' && <CvAnalysis />}
      {tab === 'path' && <Path skills={skills} roles={meta.data?.roles || []} />}
      {tab === 'plan' && <Plan skills={skills} />}
      {tab === 'fit' && <Fit skills={skills} />}
      {tab === 'interview' && <Interview roles={meta.data?.roles || []} />}
      {tab === 'verify' && <Verify />}
    </>
  )
}

function CvAnalysis() {
  const { toast } = useApp()
  const [text, setText] = useState(''), [res, setRes] = useState<any>(null), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  const file = useRef<any>(null)
  const run = async (fn) => { setBusy(true); setErr(''); try { setRes(await fn()) } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  const upload = (f) => { if (!f) return; const form = new FormData(); form.append('file', f); run(() => api('/career/upload', { method: 'POST', form })) }
  return (
    <div className="split">
      <Card title="Analyse your CV" icon={FileSearch}>
        <div className="stack">
          <div className="drop" onClick={() => file.current.click()} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); upload(e.dataTransfer.files[0]) }} role="button" tabIndex={0}>
            <Upload size={28} /><b>Upload a CV</b><span className="small">PDF, Word, text or a photo/scan — up to 5 MB</span>
            <input ref={file} type="file" hidden accept=".pdf,.doc,.docx,.odt,.txt,.html,image/png,image/jpeg" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = '' }} />
          </div>
          <div className="or">or paste the text</div>
          <Textarea rows={8} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste your CV text here…" aria-label="CV text" />
          <ErrorBox>{err}</ErrorBox>
          <Button icon={Wand2} loading={busy} disabled={text.trim().length < 30} onClick={() => run(() => post('/career/analyze', { text }))}>Analyse</Button>
        </div>
      </Card>
      <Card title="What we found" icon={BrainCircuit}>
        {!res ? <Empty icon={FileSearch} title="No analysis yet">Upload or paste a CV to see skills, experience and matching careers.</Empty> : (
          <div className="stack">
            <div className="grid c2" style={{ gap: 10 }}><div className="stat"><b>{res.years ?? '—'}</b><span>Years of experience</span></div><div className="stat"><b style={{ fontSize: 20, textTransform: 'capitalize' }}>{res.education || '—'}</b><span>Education level</span></div></div>
            <div><h4 style={{ marginBottom: 8 }}>Skills detected</h4>{res.skills.length ? <div className="tags">{res.skills.map((s) => <span key={s.id} className={`tag ${s.implied ? '' : 'have'}`} title={s.implied ? 'Implied by a related skill' : `Mentioned ${s.mentions}×`}>{s.name}{s.implied && ' ·implied'}</span>)}</div> : <p className="muted small">No known skills found — add a skills section.</p>}</div>
            {res.to_verify?.length > 0 && <div className="notice warn small">Please double-check: {res.to_verify.join(', ')}.</div>}
            <div><h4 style={{ marginBottom: 8 }}>Best matching careers</h4><div className="stack-sm">{(res.top_matches || []).slice(0, 5).map((m) => <div key={m.id} className="item"><div className="grow"><div className="bold">{m.title}</div><div className="small muted">{m.city}{m.missing_names?.length ? ` · learn ${m.missing_names.slice(0, 2).join(', ')}` : ''}</div></div><Badge tone={m.fit === 'strong' ? 'ok' : m.fit === 'possible' ? 'warn' : ''}>{Math.round(m.probability * 100)}%</Badge></div>)}</div></div>
            <p className="xs faint">Percentages come from a model trained on sample data. Use them as guidance, not a promise.</p>
          </div>
        )}
      </Card>
    </div>
  )
}

function Path({ skills, roles }) {
  const [role, setRole] = useState(''), [res, setRes] = useState<any>(null), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  const run = async () => { setBusy(true); setErr(''); try { setRes(await post('/career/path', { role, have: skills })) } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  return (
    <div className="split">
      <Card title="Choose a target role" icon={Map}>
        <div className="stack">
          <Select label="I want to become…" value={role} onChange={(e) => setRole(e.target.value)} options={[{ value: '', label: 'Select a role' }, ...roles.map((r) => ({ value: r.id, label: r.name }))]} />
          {role && <div className="small muted">Needs: {roles.find((r) => r.id === role)?.required.join(', ')}</div>}
          <ErrorBox>{err}</ErrorBox>
          <Button icon={Map} loading={busy} disabled={!role} onClick={run}>Build my path</Button>
          <p className="xs faint">The A* search orders skills so related ones make the next ones faster to learn.</p>
        </div>
      </Card>
      <Card title={res ? res.role_name : 'Your path'} icon={GraduationCap}>
        {!res ? <Empty icon={Map} title="Pick a role to see your fastest route" /> : res.already_qualified ? <div className="notice">🎉 You already cover the core skills for this role. Build projects and practise interviews.</div> : (
          <div className="stack">
            <div className="row between"><b>{res.total_weeks} weeks</b><span className="small muted">vs {res.naive_weeks} weeks in a naive order</span></div>
            <Progress value={Math.min(100, (res.total_weeks / Math.max(res.naive_weeks, res.total_weeks)) * 100)} />
            <div className="stack-sm">{res.steps.map((s, i) => <div key={s.skill} className="item"><span className="step-num">{i + 1}</span><div className="grow"><div className="bold">{s.name}</div><div className="xs muted">{s.weeks} wk{s.discount_pct > 0 && ` · ${s.discount_pct}% faster thanks to related skills`}</div></div>{s.required_by_role ? <Badge tone="cyan">required</Badge> : <Badge>prerequisite</Badge>}</div>)}</div>
            <Button variant="soft" onClick={() => go('courses')}>Find courses</Button>
          </div>
        )}
      </Card>
    </div>
  )
}

function Plan({ skills }) {
  const [weeks, setWeeks] = useState(8), [res, setRes] = useState<any>(null), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  const run = async () => { setBusy(true); setErr(''); try { setRes(await post('/career/plan', { weeks, have: skills })) } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  return (
    <div className="split">
      <Card title="Your time budget" icon={Calendar}>
        <div className="stack">
          <label className="field"><span className="label">Weeks available: <b style={{ color: 'var(--text)' }}>{weeks}</b></span><input type="range" min="1" max="52" value={weeks} onChange={(e) => setWeeks(+e.target.value)} style={{ accentColor: 'var(--cyan)' }} aria-label="Weeks" /></label>
          <ErrorBox>{err}</ErrorBox><Button icon={Wand2} loading={busy} onClick={run}>Optimise my plan</Button>
          <p className="xs faint">A genetic algorithm picks the skills that unlock the most jobs within your time.</p>
        </div>
      </Card>
      <Card title="Best use of your weeks" icon={Target}>
        {!res ? <Empty icon={Calendar} title="Set your weeks and optimise" /> : (
          <div className="stack">
            <div className="row between"><b>{res.used_weeks} / {res.budget_weeks} weeks used</b></div><Progress value={(res.used_weeks / res.budget_weeks) * 100} />
            {res.skills.length ? <div className="stack-sm">{res.skills.map((s) => <div key={s.skill} className="item"><div className="grow bold">{s.name}</div><Badge>{s.weeks} wk</Badge></div>)}</div> : <p className="muted">You already cover everything reachable in this time — try more weeks.</p>}
            {res.qualified_after?.length > 0 && <div><h4 style={{ marginBottom: 8 }}>You'd qualify for</h4><div className="tags">{res.qualified_after.map((q) => <span key={q} className="tag have">{q}</span>)}</div></div>}
          </div>
        )}
      </Card>
    </div>
  )
}

function Fit({ skills }) {
  const [res, setRes] = useState<any>(null), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  const run = async () => { setBusy(true); setErr(''); try { setRes(await post('/career/fit', { have: skills })) } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  return (
    <Card title="How well do your skills fit careers?" icon={Target} action={<Button icon={RefreshCw} loading={busy} onClick={run}>{res ? 'Refresh' : 'Calculate'}</Button>}>
      <ErrorBox>{err}</ErrorBox>
      {!res ? <Empty icon={Target} title="See your best-fit careers">A neural network estimates how likely you are to be shortlisted.</Empty> : (
        <div className="stack-sm">{res.matches.map((m) => (
          <div key={m.id} className="item" style={{ alignItems: 'flex-start' }}>
            <div className="grow"><div className="bold">{m.title} <span className="muted small">· {m.city}</span></div>
              <div className="small muted" style={{ margin: '3px 0 8px' }}>{m.missing_names.length ? `Missing: ${m.missing_names.join(', ')}` : 'You cover all required skills'}</div><Progress value={Math.round(m.probability * 100)} /></div>
            <Badge tone={m.fit === 'strong' ? 'ok' : m.fit === 'possible' ? 'warn' : ''}>{Math.round(m.probability * 100)}% · {m.fit}</Badge>
          </div>))}<p className="xs faint">Estimates use sample data and your profile ({res.years} yrs, {res.education}). They are guidance, not a prediction of hiring.</p></div>
      )}
    </Card>
  )
}

function Interview({ roles }) {
  const [role, setRole] = useState(''), [kind, setKind] = useState('behavioral'), [q, setQ] = useState<any>(null), [answer, setAnswer] = useState(''), [fb, setFb] = useState<any>(null), [busy, setBusy] = useState(''), [err, setErr] = useState('')
  const [listening, setListening] = useState(false)
  const rec = useRef<any>(null)
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
  const speak = (t: string) => { try { speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(t); u.lang = 'en-US'; speechSynthesis.speak(u) } catch { /* unsupported */ } }
  const dictate = () => {
    if (!SR) return
    if (listening) { rec.current?.stop(); return }
    const r = new SR(); r.lang = 'en-US'; r.interimResults = true; r.continuous = true; rec.current = r
    const base = answer ? answer + ' ' : ''
    r.onresult = (e: any) => setAnswer(base + Array.from(e.results).map((x: any) => x[0].transcript).join(' '))
    r.onend = () => setListening(false); r.onerror = () => setListening(false)
    r.start(); setListening(true)
  }
  const next = async () => { setBusy('q'); setErr(''); setFb(null); setAnswer(''); try { setQ(await post('/career/interview/question', { role, kind, previous: q?.question })) } catch (e: any) { setErr(e.message) } finally { setBusy('') } }
  const submit = async () => { setBusy('f'); setErr(''); try { setFb(await post('/career/interview/feedback', { answer, question: q.question })) } catch (e: any) { setErr(e.message) } finally { setBusy('') } }
  return (
    <div className="split">
      <Card title="Practice question" icon={MessageSquare}>
        <div className="stack">
          <div className="grid c2"><Select label="Role (optional)" value={role} onChange={(e) => setRole(e.target.value)} options={[{ value: '', label: 'Any role' }, ...roles.map((r) => ({ value: r.id, label: r.name }))]} />
            <div className="field"><label>Type</label><Chips options={[['behavioral', 'Behavioral'], ['technical', 'Technical']]} value={kind} onChange={setKind} /></div></div>
          <Button variant={q ? 'soft' : 'primary'} icon={RefreshCw} loading={busy === 'q'} onClick={next}>{q ? 'New question' : 'Give me a question'}</Button>
          {q && <><div className="notice" style={{ fontSize: 16 }}><div className="row between"><b>{q.question}</b><button className="icon-btn" style={{ width: 36, height: 36 }} aria-label="Read the question aloud" onClick={() => speak(q.question)}><Volume2 size={17} /></button></div></div><ul className="small muted" style={{ margin: 0, paddingLeft: 18 }}>{q.tips.map((t) => <li key={t}>{t}</li>)}</ul>
            <Textarea rows={7} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Type your answer as you would say it…" aria-label="Your answer" /><ErrorBox>{err}</ErrorBox>
            <div className="row wrap"><Button icon={Send} loading={busy === 'f'} disabled={answer.trim().length < 20} onClick={submit}>Get feedback</Button>{SR ? <Button variant={listening ? 'danger' : 'soft'} icon={listening ? Square : Mic} onClick={dictate}>{listening ? 'Stop recording' : 'Answer by voice'}</Button> : <span className="xs faint">Voice answers work in Chrome, Edge and Safari.</span>}</div></>}
        </div>
      </Card>
      <Card title="Coach feedback" icon={BrainCircuit}>
        {!fb ? <Empty icon={MessageSquare} title="Answer a question to get feedback" /> : (
          <div className="stack">
            <div className="row" style={{ gap: 16 }}><div className="ring" style={{ '--p': fb.score } as React.CSSProperties}><b>{fb.score}</b></div><div className="small muted">Structure score — based on detail, actions and results.</div></div>
            {fb.strengths.length > 0 && <div><h4 style={{ marginBottom: 6, color: 'var(--ok)' }}>Strengths</h4><ul className="small" style={{ margin: 0, paddingLeft: 18 }}>{fb.strengths.map((s) => <li key={s}>{s}</li>)}</ul></div>}
            {fb.suggestions.length > 0 && <div><h4 style={{ marginBottom: 6, color: 'var(--warn)' }}>To improve</h4><ul className="small" style={{ margin: 0, paddingLeft: 18 }}>{fb.suggestions.map((s) => <li key={s}>{s}</li>)}</ul></div>}
            {fb.coach && <div className="notice" style={{ whiteSpace: 'pre-line' }}>{fb.coach}</div>}
            <div className="tags">{fb.framework.map((f) => <span className="tag" key={f}>{f}</span>)}</div>
          </div>
        )}
      </Card>
    </div>
  )
}

function Verify() {
  const { toast, refreshCounts } = useApp()
  const cat = useLoad(() => get('/skills/quiz/catalog'), [])
  const [quiz, setQuiz] = useState<any>(null), [ans, setAns] = useState<number[]>([]), [res, setRes] = useState<any>(null), [busy, setBusy] = useState(''), [err, setErr] = useState('')
  const start = async (skill: string) => { setBusy(skill); setErr(''); setRes(null); try { const q = await post('/skills/quiz/start', { skill }); setQuiz(q); setAns(q.questions.map(() => -1)) } catch (e: any) { toast(e.message, 'bad') } finally { setBusy('') } }
  const submit = async () => { setBusy('submit'); try { const r = await post('/skills/quiz/submit', { attempt_id: quiz.attempt_id, answers: ans }); setRes(r); cat.reload(true); refreshCounts(); if (r.passed) toast(`${quiz.skill} verified ✔`, 'ok') } catch (e: any) { setErr(e.message) } finally { setBusy('') } }
  if (quiz) return (
    <Card title={`${quiz.skill} quiz`} icon={BadgeCheck} action={<Button size="sm" variant="soft" onClick={() => { setQuiz(null); setRes(null) }}>Close</Button>}>
      <div className="stack">
        {quiz.questions.map((q: any, i: number) => (
          <div key={i} className="editor-block"><b>{i + 1}. {q.question}</b>
            <div className="stack-sm">{q.options.map((o: string, j: number) => {
              const state = res ? (j === res.correct[i] ? 'ok' : ans[i] === j ? 'bad' : '') : ''
              return <label key={j} className={`item click quiz-opt ${ans[i] === j ? 'active' : ''} ${state}`}><input type="radio" name={`q${i}`} checked={ans[i] === j} disabled={!!res} onChange={() => setAns(ans.map((a, k) => (k === i ? j : a)))} /><span>{o}</span></label>
            })}</div></div>))}
        <ErrorBox>{err}</ErrorBox>
        {res ? <div className={res.passed ? 'notice' : 'error'}><b>{res.score}/{res.total}</b> — {res.passed ? `Great! “${quiz.skill}” now has a verified badge that recruiters can see.` : `You need ${quiz.pass_score}/${res.total}. Review the topic and retry in 5 minutes.`}</div>
          : <Button icon={BadgeCheck} loading={busy === 'submit'} disabled={ans.some((a) => a < 0)} onClick={submit}>Submit answers</Button>}
      </div>
    </Card>
  )
  return (
    <Card title="Prove your skills" icon={BadgeCheck}>
      <p className="muted small" style={{ marginBottom: 14 }}>Pass a 5-question quiz (4 correct) to earn a <b>verified</b> badge. Recruiters see it next to your skill and your job-match score gets a small boost.</p>
      <LoadView state={cat}>{(items: any[]) => <div className="grid auto">{items.map((c) => (
        <div key={c.skill} className="item"><div className="logo-sq"><BadgeCheck size={20} /></div><div className="grow"><div className="bold">{c.skill}</div><div className="xs muted">{c.verified ? `Verified ${c.verified.date} · ${c.verified.score}/${c.verified.total}` : `${c.questions} questions`}</div></div>
          <Button size="sm" variant={c.verified ? 'soft' : 'primary'} loading={busy === c.skill} onClick={() => start(c.skill)}>{c.verified ? 'Retake' : 'Start'}</Button></div>))}</div>}</LoadView>
    </Card>
  )
}
