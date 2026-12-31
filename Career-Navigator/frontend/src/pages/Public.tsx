import React, { useEffect, useState } from 'react'
import { BadgeCheck, Download, MapPin, Sparkles } from 'lucide-react'
import { get } from '../api'
import { Brand, Button, Loading } from '../components/ui'
import { Paper } from './Resume'
import type { ResumeData } from '../types'

// Public, read-only CV page that anyone can open from a shared link or QR code — no account needed.
export default function PublicProfile({ slug }: { slug: string }) {
  const [d, setD] = useState<any>(null), [err, setErr] = useState('')
  useEffect(() => { get(`/public/${slug}`).then(setD).catch((e) => setErr(e.message)) }, [slug])
  useEffect(() => { if (d) document.title = `${d.name} — Career Navigator` }, [d])
  const home = () => { location.hash = '' }
  if (err) return <div className="auth"><div className="card auth-card" style={{ textAlign: 'center', maxWidth: 440 }}><Brand /><h2>Profile not available</h2><p className="muted">This profile is private or the link is wrong.</p><Button onClick={home}>Go to Career Navigator</Button></div></div>
  if (!d) return <div className="content"><Loading /></div>
  const cv: ResumeData & { photo?: string } = {
    name: d.name, email: d.email || '', phone: d.phone || '', location: d.location, headline: d.headline, summary: d.about, skills: d.skills,
    experience: (d.experience || []).map((e: any) => ({ ...e, current: false, bullets: String(e.description || '').split('\n').filter(Boolean) })), education: d.education || [], projects: d.projects || [],
    languages: d.languages || [], certifications: d.certifications || [], links: d.links || {},
  }
  return (
    <main className="public-page">
      <header className="row between wrap" style={{ marginBottom: 18 }}><Brand /><div className="row wrap"><Button variant="ghost" size="sm" icon={Sparkles} onClick={home}>Build your own CV</Button><a href={`/api/public/${slug}/cv.pdf`} target="_blank" rel="noopener noreferrer"><Button size="sm" icon={Download}>Download PDF</Button></a></div></header>
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row wrap" style={{ gap: 16 }}>
          {d.picture ? <div className="avatar xl"><img src={d.picture} alt="" /></div> : <div className="avatar xl">{d.name.split(' ').map((w: string) => w[0]).slice(0, 2).join('')}</div>}
          <div className="grow"><h1 style={{ fontSize: 28 }}>{d.name}</h1><div className="muted">{d.headline}</div><div className="small faint row" style={{ gap: 6, marginTop: 4 }}><MapPin size={14} />{d.location}{d.open_to_work && <span className="badge ok" style={{ marginLeft: 8 }}>Open to work</span>}</div></div>
        </div>
        {d.verified_skills?.length > 0 && <div style={{ marginTop: 16 }}><div className="label" style={{ marginBottom: 8 }}>Skills verified by quiz</div><div className="tags">{d.verified_skills.map((v: any) => <span key={v.skill} className="tag ver"><BadgeCheck size={13} />{v.skill} · {v.score}/{v.total}</span>)}</div></div>}
      </div>
      <Paper d={cv} spec={d.spec} photo={d.spec.photo ? d.picture : undefined} />
      <p className="xs faint center" style={{ marginTop: 18 }}>Shared with Career Navigator · Verified badges come from timed skill quizzes.</p>
    </main>
  )
}
