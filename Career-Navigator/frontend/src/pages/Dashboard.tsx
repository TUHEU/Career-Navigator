import React from 'react'
import { ArrowRight, Bookmark, Briefcase, CalendarCheck, CheckCircle2, ClipboardList, FileText, Inbox, MessageCircle, Search, Sparkles, UserCheck, Users, Flag, Shield, Building2, TrendingUp, UserPlus } from 'lucide-react'
import { get, ago } from '../api'
import { go, useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Trophy } from 'lucide-react'
import { Avatar, Badge, Button, Card, Empty, LoadView, MatchBadge, PageHead, Progress, Ring, Stat, Tags } from '../components/ui'
import { StatusBadge } from './Jobs'
import { SystemStatus } from './Admin'

export default function Dashboard() {
  const { user, t, isGuest } = useApp()
  const state = useLoad(() => get('/dashboard'), [])
  const first = user.name.split(' ')[0]
  return (
    <LoadView state={state}>{(d) => (
      <>
        <PageHead title={`${t('Good day')}, ${first}`} sub={t(({ 'job seeker': 'Your career journey at a glance.', recruiter: 'Your hiring pipeline at a glance.', mentor: 'Your mentoring activity at a glance.', administrator: 'Platform health at a glance.', guest: 'Explore what Career Navigator can do for you.' } as Record<string, string>)[user.role])} />
        {d.role === 'guest' && <GuestHome d={d} />}
        {d.role === 'job seeker' && <Seeker d={d} />}
        {d.role === 'recruiter' && <RecruiterHome d={d} />}
        {d.role === 'mentor' && <MentorHome d={d} />}
        {d.role === 'administrator' && <AdminHome d={d} />}
      </>
    )}</LoadView>
  )
}

const Hero = ({ title, text, children }) => <div className="hero"><div><h2 className="grad-text">{title}</h2><p>{text}</p><div className="row wrap">{children}</div></div><img src="/logo.png" alt="" style={{ width: 120, borderRadius: 28, boxShadow: '0 0 40px var(--glow)' }} /></div>

function GuestHome({ d }) {
  const { signOut } = useApp()
  return (
    <>
      <Hero title="Find your next step" text="Browse real openings, meet mentors, analyse your CV and chat with our career AI â€” no account needed. Create one to apply and unlock everything.">
        <Button icon={Search} onClick={() => go('jobs')}>Browse jobs</Button><Button variant="ghost" icon={UserPlus} onClick={signOut}>Create free account</Button>
      </Hero>
      <div className="grid c3" style={{ marginBottom: 18 }}><Stat icon={Briefcase} value={d.stats.jobs} label="Open positions" /><Stat icon={Building2} value={d.stats.companies} label="Hiring companies" /><Stat icon={Users} value={d.stats.mentors} label="Mentors" /></div>
      <Card title="Featured openings" icon={Briefcase} action={<Button size="sm" variant="ghost" onClick={() => go('jobs')}>See all</Button>}>
        <div className="stack-sm">{d.featured.map((j) => <div key={j.id} className="item click" onClick={() => go('jobs', j.id)}><div className="logo-sq">{j.company[0]}</div><div className="grow"><div className="bold">{j.title}</div><div className="small muted">{j.company} Â· {j.location}</div></div><Badge tone="cyan">{j.type}</Badge></div>)}</div>
      </Card>
    </>
  )
}

function CareerScore() {
  const state = useLoad(() => get('/me/progress'), [])
  const p = state.data
  if (!p) return null
  const badgeIcons: Record<string, string> = { 'profile-pro': '🧑‍💼', 'first-cv': '📄', 'first-app': '🚀', verified: '✅', mentored: '🤝', interview: '🎤', shared: '🔗', voice: '💬' }
  return (
    <Card title="Your career score" icon={Trophy} style={{ marginBottom: 18 }} action={<Badge tone="violet">{p.level}</Badge>}>
      <div className="score-grid"><Ring value={p.score} />
        <div className="stack-sm"><div className="small muted">{p.score >= 100 ? 'Top level reached — amazing!' : `${p.next_level_at - p.score} points to the next level`}</div><Progress value={(p.score / p.next_level_at) * 100} />
          <div className="row wrap" style={{ gap: 8 }}>{p.next_actions.map((a: any) => <button key={a.label} className="chip" onClick={() => go(a.page)}>+{a.gain} · {a.label}</button>)}</div></div></div>
      <div className="badges" style={{ marginTop: 16 }}>{p.badges.map((b: any) => <div key={b.id} className={`badge-tile ${b.earned ? 'on' : ''}`} title={b.hint}><span className="em" aria-hidden="true">{badgeIcons[b.id] || '⭐'}</span><b>{b.name}</b>{!b.earned && <span className="xs">{b.hint}</span>}</div>)}</div>
    </Card>
  )
}

function Seeker({ d }: { d: any }) {
  const s = d.stats
  return (
    <>
      <div className="grid c4" style={{ marginBottom: 18 }}>
        <Stat icon={ClipboardList} value={s.applications} label="Applications" /><Stat icon={TrendingUp} value={s.active} label="In progress" />
        <Stat icon={CalendarCheck} value={s.interviews} label="Interviews" /><Stat icon={Bookmark} value={s.saved} label="Saved jobs" />
      </div>
      <CareerScore />
      <div className="split">
        <div className="stack">
          <Card title="Recommended for you" icon={Sparkles} action={<Button size="sm" variant="ghost" onClick={() => go('jobs')}>All jobs</Button>}>
            {d.recommended.length === 0 ? <Empty icon={Search} title="No recommendations yet">Add your skills to your profile to see matched jobs.</Empty> : (
              <div className="stack-sm">{d.recommended.map((j) => (
                <div key={j.id} className="item click" onClick={() => go('jobs', j.id)}>
                  <div className="logo-sq">{j.company[0]}</div>
                  <div className="grow"><div className="bold ellipsis">{j.title}</div><div className="small muted ellipsis">{j.company} Â· {j.location} Â· {j.type}</div></div>
                  <MatchBadge score={j.match?.score || 0} />
                </div>))}</div>
            )}
          </Card>
          <Card title="Recent applications" icon={ClipboardList} action={<Button size="sm" variant="ghost" onClick={() => go('applications')}>View all</Button>}>
            {d.recent_applications.length === 0 ? <Empty icon={ClipboardList} title="No applications yet">Apply to a job and track it here.</Empty> : (
              <div className="stack-sm">{d.recent_applications.map((a) => <div key={a.id} className="item"><div className="grow"><div className="bold">{a.job_title}</div><div className="small muted">{a.company} Â· {ago(a.updated_at)}</div></div><StatusBadge status={a.status} /></div>)}</div>
            )}
          </Card>
        </div>
        <div className="stack">
          <Card title="Profile strength" icon={UserCheck}>
            <div className="row" style={{ gap: 18 }}><Ring value={d.completeness.percent} /><div className="grow small muted">{d.completeness.percent >= 100 ? 'Your profile is complete â€” great work!' : 'A complete profile gets you better matches and more recruiter views.'}</div></div>
            <Button variant="soft" block style={{ marginTop: 14 }} onClick={() => go('profile')}>Edit profile</Button>
          </Card>
          <Card title="Next steps" icon={CheckCircle2}>
            {d.next_steps.length === 0 ? <p className="muted small">You're all caught up. Keep exploring jobs and mentors! ðŸŽ‰</p> : (
              <div className="stack-sm">{d.next_steps.map((n, i) => <button key={i} className="item click" style={{ textAlign: 'left' }} onClick={() => go(n.page)}><span className="step-num">{i + 1}</span><span className="grow small">{n.text}</span><ArrowRight size={16} className="muted" /></button>)}</div>
            )}
          </Card>
          <Card title="Quick actions" icon={Sparkles}>
            <div className="grid c2" style={{ gap: 10 }}>
              <Button variant="soft" icon={FileText} onClick={() => go('resume')}>CV Builder</Button><Button variant="soft" icon={Sparkles} onClick={() => go('studio')}>Career Studio</Button>
              <Button variant="soft" icon={Users} onClick={() => go('mentors')}>Mentors</Button><Button variant="soft" icon={MessageCircle} onClick={() => go('assistant')}>Ask AI</Button>
            </div>
          </Card>
        </div>
      </div>
    </>
  )
}

function RecruiterHome({ d }) {
  const s = d.stats, max = Math.max(1, ...(Object.values(d.pipeline) as number[]))
  return (
    <>
      <div className="grid c4" style={{ marginBottom: 18 }}>
        <Stat icon={Briefcase} value={s.open_jobs} label="Open jobs" /><Stat icon={Users} value={s.applicants} label="Applicants" />
        <Stat icon={TrendingUp} value={s.new_this_week} label="New this week" /><Stat icon={CheckCircle2} value={s.shortlisted} label="Shortlisted+" />
      </div>
      <div className="split">
        <Card title="Latest applicants" icon={Users} action={<Button size="sm" variant="ghost" onClick={() => go('applicants')}>Manage</Button>}>
          {d.recent_applications.length === 0 ? <Empty icon={Users} title="No applicants yet">Post a job to start receiving applications.</Empty> : (
            <div className="stack-sm">{d.recent_applications.map((a) => (
              <div key={a.id} className="item click" onClick={() => go('applicants')}>
                <Avatar user={a.applicant} /><div className="grow"><div className="bold">{a.applicant.name}</div><div className="small muted ellipsis">{a.job_title} Â· {ago(a.created_at)}</div></div><MatchBadge score={a.applicant.match.score} />
              </div>))}</div>
          )}
        </Card>
        <div className="stack">
          <Card title="Pipeline" icon={ClipboardList}><div className="bars">{(Object.entries(d.pipeline) as [string, any][]).map(([k, v]) => <div className="bar-row" key={k}><span className="muted">{k}</span><div className="progress"><i style={{ width: `${(v / max) * 100}%` }} /></div><b>{v}</b></div>)}</div></Card>
          <Card title="Your jobs" icon={Briefcase} action={<Button size="sm" variant="ghost" onClick={() => go('postings')}>Open</Button>}>
            {d.top_jobs.map((j) => <div key={j.id} className="row between" style={{ padding: '8px 0' }}><span className="ellipsis grow">{j.title}</span><Badge tone={j.status === 'open' ? 'ok' : ''}>{j.applicants} applicants</Badge></div>)}
            {!d.top_jobs.length && <Button icon={Briefcase} block onClick={() => go('postings')}>Post your first job</Button>}
          </Card>
        </div>
      </div>
    </>
  )
}

function MentorHome({ d }) {
  const s = d.stats
  return (
    <>
      <div className="grid c4" style={{ marginBottom: 18 }}><Stat icon={Inbox} value={s.pending} label="Pending requests" /><Stat icon={UserCheck} value={s.mentees} label="Active mentees" /><Stat icon={CheckCircle2} value={s.completed} label="Completed" /><Stat icon={Users} value={s.total} label="All requests" /></div>
      <div className="grid c2">
        <Card title="Pending requests" icon={Inbox} action={<Button size="sm" variant="ghost" onClick={() => go('requests')}>Review</Button>}>
          {d.pending.length === 0 ? <Empty icon={Inbox} title="No pending requests" /> : <div className="stack-sm">{d.pending.map((r) => <div key={r.id} className="item click" onClick={() => go('requests')}><Avatar user={r.mentee} /><div className="grow"><div className="bold">{r.requester_name}</div><div className="small muted ellipsis">{r.goal || r.message}</div></div></div>)}</div>}
        </Card>
        <Card title="Your mentees" icon={UserCheck} action={<Button size="sm" variant="ghost" onClick={() => go('mentees')}>All</Button>}>
          {d.mentees.length === 0 ? <Empty icon={UserCheck} title="No mentees yet" /> : <div className="stack-sm">{d.mentees.map((m) => <div key={m.id} className="item click" onClick={() => go('messages', m.thread_id)}><Avatar user={m} /><div className="grow"><div className="bold">{m.name}</div><div className="small muted ellipsis">{m.desired_role || m.headline}</div></div><MessageCircle size={18} className="muted" /></div>)}</div>}
        </Card>
      </div>
    </>
  )
}

function AdminHome({ d }) {
  return (
    <>
      <div className="grid c4" style={{ marginBottom: 18 }}>{(Object.entries(d.stats) as [string, any][]).map(([k, v], i) => <Stat key={k} icon={[Users, Users, Building2, Users, Briefcase, ClipboardList, MessageCircle, Flag, Shield][i] || Users} value={v} label={k[0].toUpperCase() + k.slice(1)} />)}</div>
      <div className="grid c2">
        <Card title="Newest members" icon={Users} action={<Button size="sm" variant="ghost" onClick={() => go('users')}>Manage</Button>}><div className="stack-sm">{d.recent_users.map((u) => <div key={u.id} className="item"><Avatar user={u} /><div className="grow"><div className="bold">{u.name}</div><div className="small muted">{ago(u.created_at)}</div></div><Badge tone="cyan">{u.role}</Badge></div>)}</div></Card>
        <SystemStatus />
        <Card title="Recent activity" icon={Shield} action={<Button size="sm" variant="ghost" onClick={() => go('audit')}>Audit log</Button>}>
          {d.audit.length === 0 ? <Empty icon={Shield} title="No activity yet" /> : <div className="stack-sm">{d.audit.map((a) => <div key={a.id} className="row between small"><span>{a.action}{a.subject && <span className="muted"> Â· {a.subject}</span>}</span><span className="faint xs">{ago(a.time)}</span></div>)}</div>}
        </Card>
      </div>
    </>
  )
}
