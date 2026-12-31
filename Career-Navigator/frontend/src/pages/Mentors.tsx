import React, { useState } from 'react'
import { Sparkles, Check, Inbox, MessageCircle, Search, Send, UserCheck, Users, X, Clock, Award } from 'lucide-react'
import { ago, get, patch, post } from '../api'
import { go, useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Avatar, Badge, Button, Card, Chips, Empty, ErrorBox, Input, LoadView, Modal, PageHead, Tabs, Tags, Textarea } from '../components/ui'

export function Mentors() {
  const { user, toast, isGuest, signOut } = useApp()
  const [q, setQ] = useState(''), [req, setReq] = useState<any>(null)
  const state = useLoad(() => get('/mentors?q=' + encodeURIComponent(q)), [q])
  const best = useLoad(() => (user.role === 'job seeker' ? get('/mentors/recommend') : Promise.resolve([])), [])
  return (
    <>
      <PageHead title="Mentors" sub="Experienced professionals ready to guide your career." />
      <div style={{ marginBottom: 18 }}><Input icon={Search} placeholder="Search by name, company or focus (e.g. DevOps)" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search mentors" /></div>
      {user.role === 'job seeker' && !q && (best.data || []).length > 0 && (
        <div style={{ marginBottom: 22 }}><h3 className="row" style={{ gap: 8, marginBottom: 12 }}><Sparkles size={18} color="var(--violet)" />Best matches for you</h3>
          <div className="grid auto">{(best.data || []).filter((m: any) => m.match >= 25).slice(0, 3).map((m: any) => (
            <Card key={m.id} className="match-card pad-sm"><div className="stack-sm"><div className="row"><Avatar user={m} /><div className="grow"><b>{m.name}</b><div className="xs muted">{m.title}{m.company && ` · ${m.company}`}</div></div><Badge tone="violet">{m.match}% match</Badge></div>
              <ul className="xs muted" style={{ margin: 0, paddingLeft: 16 }}>{m.reasons.map((r: string) => <li key={r}>{r}</li>)}</ul><Button size="sm" icon={Send} onClick={() => setReq(m)}>Request mentorship</Button></div></Card>))}</div></div>)}
      <LoadView state={state} empty={<Empty icon={Users} title="No mentors found" />}>
        {(items) => <div className="grid auto">{items.map((m) => (
          <Card key={m.id}><div className="stack-sm">
            <div className="row"><Avatar user={m} size="lg" /><div className="grow"><h4>{m.name}</h4><div className="small muted">{m.title}{m.company && ` · ${m.company}`}</div><div className="xs faint">{m.location}</div></div></div>
            <p className="small muted">{m.bio}</p><Tags items={m.focus} />
            <div className="row between small muted"><span className="row" style={{ gap: 5 }}><Award size={14} />{m.years_experience} yrs</span><span className="row" style={{ gap: 5 }}><Clock size={14} />{m.availability}</span></div>
            {user.role === 'job seeker' && (m.request ? (m.request.status === 'Accepted' ? <Button icon={MessageCircle} onClick={() => go('messages', m.request.thread_id)}>Open chat</Button> : <Button disabled>Request pending</Button>) : <Button icon={Send} onClick={() => setReq(m)}>Request mentorship</Button>)}
            {isGuest && <Button variant="ghost" onClick={signOut}>Create account to connect</Button>}
          </div></Card>))}</div>}
      </LoadView>
      {req && <RequestModal mentor={req} onClose={() => setReq(null)} onDone={() => { setReq(null); state.reload(true); toast('Request sent ✔', 'ok') }} />}
    </>
  )
}
function RequestModal({ mentor, onClose, onDone }) {
  const [goal, setGoal] = useState(''), [msg, setMsg] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const send = async () => { setBusy(true); setErr(''); try { await post('/mentor-requests', { mentor_id: mentor.id, goal, message: msg }); onDone() } catch (e: any) { setErr(e.message); setBusy(false) } }
  return (
    <Modal title={`Ask ${mentor.name.split(' ').slice(0, 2).join(' ')} to mentor you`} onClose={onClose} footer={<><Button variant="soft" onClick={onClose}>Cancel</Button><Button icon={Send} loading={busy} onClick={send}>Send request</Button></>}>
      <div className="stack"><ErrorBox>{err}</ErrorBox><Input label="Your goal" placeholder="e.g. Prepare for backend interviews" value={goal} onChange={(e) => setGoal(e.target.value)} maxLength={140} />
        <Textarea label="Introduce yourself" rows={5} placeholder="Tell them about your background and what help you're looking for…" value={msg} onChange={(e) => setMsg(e.target.value)} /></div>
    </Modal>
  )
}

export function Requests() {
  const { toast } = useApp()
  const [tab, setTab] = useState('Pending')
  const state = useLoad(() => get('/mentor-requests'), [])
  const act = async (r, status) => { try { const res = await patch(`/mentor-requests/${r.id}`, { status }); toast(status === 'Accepted' ? 'Accepted — chat opened 💬' : `Request ${status.toLowerCase()}`, 'ok'); state.reload(true); if (status === 'Accepted') go('messages', res.thread_id) } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="Mentorship requests" sub="Review who wants your guidance." />
      <div style={{ marginBottom: 18 }}><Tabs value={tab} onChange={setTab} tabs={['Pending', 'Accepted', 'Declined', 'Completed']} /></div>
      <LoadView state={state.data ? { ...state, data: state.data.filter((r) => r.status === tab) } : state} empty={<Empty icon={Inbox} title={`No ${tab.toLowerCase()} requests`} />}>
        {(items) => <div className="stack">{items.map((r) => (
          <Card key={r.id}><div className="row" style={{ alignItems: 'flex-start' }}>
            <Avatar user={r.mentee} size="lg" /><div className="grow stack-sm"><div><h4>{r.requester_name}</h4><div className="small muted">{r.mentee?.headline || r.mentee?.desired_role} · {ago(r.created_at)}</div></div>
              {r.goal && <Badge tone="cyan">Goal: {r.goal}</Badge>}<p className="muted">{r.message}</p><Tags items={r.mentee?.skills || []} limit={8} />
              <div className="row wrap">{r.status === 'Pending' && <><Button icon={Check} onClick={() => act(r, 'Accepted')}>Accept</Button><Button variant="danger" icon={X} onClick={() => act(r, 'Declined')}>Decline</Button></>}
                {r.status === 'Accepted' && <><Button icon={MessageCircle} onClick={() => go('messages', r.thread_id)}>Message</Button><Button variant="soft" icon={Check} onClick={() => act(r, 'Completed')}>Mark completed</Button></>}</div></div></div></Card>))}</div>}
      </LoadView>
    </>
  )
}

export function Mentees() {
  const state = useLoad(() => get('/mentor-requests'), [])
  return (
    <>
      <PageHead title="My mentees" sub="People you're currently guiding." />
      <LoadView state={state.data ? { ...state, data: state.data.filter((r) => r.status === 'Accepted') } : state} empty={<Empty icon={UserCheck} title="No active mentees yet">Accept a request to start mentoring.</Empty>}>
        {(items) => <div className="grid auto">{items.map((r) => (
          <Card key={r.id}><div className="stack-sm"><div className="row"><Avatar user={r.mentee} size="lg" /><div className="grow"><h4>{r.requester_name}</h4><div className="small muted">{r.mentee?.desired_role || r.mentee?.headline}</div></div></div>
            {r.goal && <Badge tone="cyan">Goal: {r.goal}</Badge>}<Tags items={r.mentee?.skills || []} limit={8} /><Button icon={MessageCircle} onClick={() => go('messages', r.thread_id)}>Open chat</Button></div></Card>))}</div>}
      </LoadView>
    </>
  )
}
