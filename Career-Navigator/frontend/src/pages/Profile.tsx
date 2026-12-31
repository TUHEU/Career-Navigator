import React, { useRef, useState } from 'react'
import QRCode from 'qrcode'
import { Copy, ExternalLink, QrCode, Share2, Camera, Globe, KeyRound, Palette, Plus, Save, Shield, Trash2, User as UserIcon } from 'lucide-react'
import { api, del, get, post, put } from '../api'
import { useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Avatar, Button, Card, Chips, Confirm, ErrorBox, Input, Loading, PageHead, Ring, Select, Switch, Tabs, TagInput, Textarea } from '../components/ui'

const LEVELS = ['Basic', 'Conversational', 'Fluent', 'Native']
const blank = { edu: () => ({ id: '', school: '', degree: '', field: '', start: '', end: '', details: '' }), exp: () => ({ id: '', title: '', company: '', location: '', start: '', end: '', description: '' }) }

export default function Profile() {
  const { user, setUser, toast, refreshCounts, t } = useApp()
  const state = useLoad(() => get('/profile'), [])
  const [tab, setTab] = useState('profile')
  if (!state.data) return <Loading />
  return (
    <>
      <PageHead title={t('Profile & settings')} sub={t('Keep profile details current to improve matches and recommendations.')} />
      <div style={{ marginBottom: 18 }}><Tabs value={tab} onChange={setTab} tabs={[['profile', t('Profile'), UserIcon], ['preferences', t('Preferences'), Palette], ['security', t('Account & security'), Shield]]} /></div>
      {tab === 'profile' && <ProfileForm initial={state.data} onSaved={(p) => { state.setData(p); setUser({ ...user, name: p.name, profile: { ...user.profile, ...p } }); toast('Profile saved', 'ok') }} onPhoto={(p) => { state.setData({ ...state.data, picture: p.picture, completeness: p.completeness || state.data.completeness }); setUser({ ...user, profile: { ...user.profile, picture: p.picture } }) }} />}
      {tab === 'preferences' && <Preferences />}
      {tab === 'security' && <Security />}
    </>
  )
}

function ProfileForm({ initial, onSaved, onPhoto }) {
  const { user, toast } = useApp()
  const [p, setP] = useState(initial), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const file = useRef<any>(null)
  const set = (k) => (e) => setP({ ...p, [k]: e.target.value })
  const role = user.role
  const photo = async (f) => { if (!f) return; const form = new FormData(); form.append('file', f); try { onPhoto(await api('/profile/photo', { method: 'POST', form })); toast('Photo updated', 'ok') } catch (e: any) { toast(e.message, 'bad') } }
  const removePhoto = async () => { onPhoto(await del('/profile/photo')); setP({ ...p, picture: '' }) }
  const save = async (e) => { e.preventDefault(); setBusy(true); setErr(''); try { const { picture, completeness, ...body } = p; onSaved(await put('/profile', body)) } catch (x: any) { setErr(x.message) } finally { setBusy(false) } }
  const list = (key, i, patch) => setP({ ...p, [key]: p[key].map((x, j) => (j === i ? { ...x, ...patch } : x)) })

  return (
    <form className="stack" onSubmit={save} style={{ paddingBottom: 70 }}>
      <Card>
        <div className="row wrap" style={{ gap: 22 }}>
          <div style={{ position: 'relative' }}><Avatar name={p.name} picture={p.picture} size="xl" /><button type="button" className="icon-btn" style={{ position: 'absolute', right: -6, bottom: -6 }} aria-label="Change photo" onClick={() => file.current.click()}><Camera size={18} /></button><input ref={file} hidden type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => { photo(e.target.files?.[0]); e.target.value = '' }} /></div>
          <div className="grow"><h2>{p.name}</h2><div className="muted">{user.email}</div>{p.picture && <button type="button" className="link-btn small" onClick={removePhoto}>Remove photo</button>}</div>
          <div className="row" style={{ gap: 14 }}><Ring value={p.completeness?.percent ?? 0} /><div className="small muted" style={{ maxWidth: 160 }}>Profile completeness</div></div>
        </div>
      </Card>
      <ErrorBox>{err}</ErrorBox>
      <Card title="Basic information" icon={UserIcon}>
        <div className="form-grid">
          <Input label="Full name" value={p.name || ''} onChange={set('name')} required minLength={2} /><Input label="Phone" value={p.personal_phone || ''} onChange={set('personal_phone')} />
          <Input label="Location" value={p.location || ''} onChange={set('location')} placeholder="YaoundÃƒÂ©, Cameroon" /><Input label={role === 'mentor' ? 'Headline' : 'Headline'} value={p.headline || ''} onChange={set('headline')} maxLength={140} />
          {role === 'job seeker' && <Input label="Target role" value={p.desired_role || ''} onChange={set('desired_role')} placeholder="e.g. Full-stack developer" />}
          <Textarea className="full" label={role === 'recruiter' ? 'About you' : 'About me'} rows={4} value={p.about || ''} onChange={set('about')} maxLength={1500} />
        </div>
      </Card>

      {role === 'job seeker' && (
        <>
          <Card title="Skills"><TagInput value={p.skills || []} onChange={(skills) => setP({ ...p, skills })} placeholder="Add a skill, e.g. React" /></Card>
          <Card title="Experience" action={<Button type="button" size="sm" variant="soft" icon={Plus} onClick={() => setP({ ...p, experience: [...(p.experience || []), blank.exp()] })}>Add</Button>}>
            <div className="stack">{(p.experience || []).map((x, i) => <div key={x.id || i} className="editor-block"><div className="form-grid"><Input label="Title" value={x.title} onChange={(e) => list('experience', i, { title: e.target.value })} /><Input label="Company" value={x.company} onChange={(e) => list('experience', i, { company: e.target.value })} /><Input label="Start (year)" value={x.start} onChange={(e) => list('experience', i, { start: e.target.value })} /><Input label="End (year)" value={x.end} onChange={(e) => list('experience', i, { end: e.target.value })} /></div>
              <Textarea label="What did you do? (one achievement per line)" rows={3} value={x.description} onChange={(e) => list('experience', i, { description: e.target.value })} /><div><Button type="button" size="sm" variant="danger" icon={Trash2} onClick={() => setP({ ...p, experience: p.experience.filter((_, j) => j !== i) })}>Remove</Button></div></div>)}
              {!(p.experience || []).length && <p className="muted small">Add internships, jobs or volunteering.</p>}</div>
          </Card>
          <Card title="Education" action={<Button type="button" size="sm" variant="soft" icon={Plus} onClick={() => setP({ ...p, education: [...(p.education || []), blank.edu()] })}>Add</Button>}>
            <div className="stack">{(p.education || []).map((x, i) => <div key={x.id || i} className="editor-block"><div className="form-grid"><Input label="School" value={x.school} onChange={(e) => list('education', i, { school: e.target.value })} /><Input label="Degree" value={x.degree} onChange={(e) => list('education', i, { degree: e.target.value })} placeholder="Bachelor, MasterÃ¢â‚¬Â¦" /><Input label="Field" value={x.field} onChange={(e) => list('education', i, { field: e.target.value })} /><div className="grid c2" style={{ gap: 8 }}><Input label="Start" value={x.start} onChange={(e) => list('education', i, { start: e.target.value })} /><Input label="End" value={x.end} onChange={(e) => list('education', i, { end: e.target.value })} /></div></div><div><Button type="button" size="sm" variant="danger" icon={Trash2} onClick={() => setP({ ...p, education: p.education.filter((_, j) => j !== i) })}>Remove</Button></div></div>)}</div>
          </Card>
          <Card title="Languages, certifications & links">
            <div className="stack">
              <div className="field"><label>Languages</label>{(p.languages || []).map((l, i) => <div key={i} className="row" style={{ marginBottom: 8 }}><input className="input sm" value={l.name} aria-label="Language" onChange={(e) => setP({ ...p, languages: p.languages.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)) })} /><select className="select input sm" style={{ width: 170 }} aria-label="Level" value={l.level} onChange={(e) => setP({ ...p, languages: p.languages.map((x, j) => (j === i ? { ...x, level: e.target.value } : x)) })}>{LEVELS.map((v) => <option key={v}>{v}</option>)}</select><button type="button" className="icon-btn" aria-label="Remove language" onClick={() => setP({ ...p, languages: p.languages.filter((_, j) => j !== i) })}><Trash2 size={16} /></button></div>)}<div><Button type="button" size="sm" variant="soft" icon={Plus} onClick={() => setP({ ...p, languages: [...(p.languages || []), { name: '', level: 'Fluent' }] })}>Add language</Button></div></div>
              <div className="field"><label>Certifications</label><TagInput value={p.certifications || []} onChange={(certifications) => setP({ ...p, certifications })} /></div>
              <div className="form-grid">{['linkedin', 'github', 'website'].map((k) => <Input key={k} label={k[0].toUpperCase() + k.slice(1)} value={p.links?.[k] || ''} onChange={(e) => setP({ ...p, links: { ...p.links, [k]: e.target.value } })} placeholder="https://" />)}</div>
            </div>
          </Card>
          <ShareCard initial={initial} />
          <Card title="Visibility" icon={Globe}><div className="stack"><Switch label="Open to work" hint="Shows an Ã¢â‚¬Å“open to opportunitiesÃ¢â‚¬Â signal on your profile." checked={!!p.open_to_work} onChange={(e) => setP({ ...p, open_to_work: e.target.checked })} /><Switch label="Visible to recruiters" hint="Let recruiters find you in Talent search and message you." checked={p.visible_to_recruiters !== false} onChange={(e) => setP({ ...p, visible_to_recruiters: e.target.checked })} /></div></Card>
        </>
      )}
      {role === 'recruiter' && (
        <Card title="Company"><div className="form-grid"><Input label="Company name" value={p.company || ''} onChange={set('company')} /><Input label="Your position" value={p.position || ''} onChange={set('position')} /><Input label="Industry" value={p.industry || ''} onChange={set('industry')} /><Select label="Company size" value={p.company_size || '11-50'} onChange={set('company_size')} options={['1-10', '11-50', '51-200', '201-1000', '1000+']} /><Input className="full" label="Website" value={p.company_website || ''} onChange={set('company_website')} placeholder="https://" /><Textarea className="full" label="About the company" rows={4} value={p.company_about || ''} onChange={set('company_about')} /></div></Card>
      )}
      {role === 'mentor' && (
        <Card title="Mentor profile"><div className="form-grid"><Input label="Job title" value={p.title || ''} onChange={set('title')} /><Input label="Company" value={p.company || ''} onChange={set('company')} /><Input label="Years of experience" type="number" min="0" max="60" value={p.years_experience ?? 0} onChange={set('years_experience')} /><Input label="Availability" value={p.availability || ''} onChange={set('availability')} placeholder="Saturdays 10:00Ã¢â‚¬â€œ13:00" /><Input className="full" label="LinkedIn" value={p.linkedin || ''} onChange={set('linkedin')} /><div className="field full"><label>Focus areas</label><TagInput value={p.focus || []} onChange={(focus) => setP({ ...p, focus })} placeholder="e.g. Backend, Interview prep" /></div><Textarea className="full" label="Bio (shown to mentees)" rows={4} value={p.bio || ''} onChange={set('bio')} /></div></Card>
      )}
      <div className="row" style={{ justifyContent: 'flex-end', position: 'sticky', bottom: 80 }}><Button size="lg" icon={Save} loading={busy}>Save profile</Button></div>
    </form>
  )
}

function Preferences() {
  const { user, setUser, toast, theme, toggleTheme, t } = useApp()
  const [pr, setPr] = useState(user.preferences)
  const save = async (patch) => { const next = { ...pr, ...patch }; setPr(next); setUser({ ...user, preferences: next }); try { const r = await put('/preferences', next); setUser({ ...user, preferences: r.preferences }); toast(t('Preferences saved'), 'ok') } catch (e: any) { setPr(pr); setUser(user); toast(e.message, 'bad') } }
  return (
    <div className="stack" style={{ maxWidth: 720 }}>
      <Card title={t('Appearance & language')} icon={Palette}><div className="stack">
        <div className="field"><label>{t('Theme')}</label><Chips options={[['dark', t('Dark')], ['light', t('Light')]]} value={theme} onChange={(v) => { if (v !== theme) toggleTheme() }} /></div>
        <div className="field"><label>{t('Language')}</label><Chips options={['English', 'French']} value={pr.language} onChange={(language) => save({ language })} /></div></div></Card>
      <Card title={t('Notifications')}><div className="stack"><Switch label={t('Email notifications')} hint={t('Application updates and messages')} checked={!!pr.email_notifications} onChange={(e) => save({ email_notifications: e.target.checked })} /><Switch label={t('In-app notifications')} checked={!!pr.push_notifications} onChange={(e) => save({ push_notifications: e.target.checked })} /><Switch label={t('SMS notifications')} hint={t('Not available yet')} checked={!!pr.sms_notifications} onChange={(e) => save({ sms_notifications: e.target.checked })} /></div></Card>
    </div>
  )
}

function Security() {
  const { user, toast, signOut } = useApp()
  const [f, setF] = useState({ current_password: '', new_password: '' }), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const [off, setOff] = useState(false), [pw, setPw] = useState(''), [e2, setE2] = useState('')
  const change = async (e) => { e.preventDefault(); setBusy(true); setErr(''); try { await post('/auth/change-password', f); toast('Password changed Ã¢â‚¬â€ please sign in again', 'ok'); setTimeout(signOut, 1200) } catch (x: any) { setErr(x.message) } finally { setBusy(false) } }
  const deactivate = async () => { try { await del('/auth/account', { password: pw }); signOut() } catch (x: any) { setE2(x.message) } }
  return (
    <div className="stack" style={{ maxWidth: 720 }}>
      <Card title="Change password" icon={KeyRound}><form className="stack" onSubmit={change}><ErrorBox>{err}</ErrorBox><Input password label="Current password" value={f.current_password} onChange={(e) => setF({ ...f, current_password: e.target.value })} autoComplete="current-password" required /><Input password label="New password" hint="At least 8 characters with a letter and a number." value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} autoComplete="new-password" required /><div><Button loading={busy}>Update password</Button></div></form></Card>
      <Card title="Deactivate account" icon={Trash2}><p className="muted small" style={{ marginBottom: 12 }}>Your profile disappears and you are signed out everywhere. {user.role === 'recruiter' && 'Your open jobs will be closed.'}</p><Button variant="danger" onClick={() => setOff(true)} disabled={user.demo}>{user.demo ? 'Not available for demo accounts' : 'Deactivate my account'}</Button></Card>
      {off && <Confirm danger title="Deactivate your account?" yes="Deactivate" onNo={() => setOff(false)} onYes={deactivate} text={<div className="stack-sm"><span>Enter your password to confirm.</span><ErrorBox>{e2}</ErrorBox><Input password value={pw} onChange={(e) => setPw(e.target.value)} aria-label="Password" /></div>} />}
    </div>
  )
}

function ShareCard({ initial }: { initial: any }) {
  const { toast } = useApp()
  const [st, setSt] = useState({ enabled: !!initial.public_enabled, slug: initial.public_slug as string | undefined, show_contact: !!initial.public_show_contact, template: (initial.public_template || 'modern') as string, views: initial.public_views || 0 })
  const tpls = useLoad(() => get('/resumes/templates'), [])
  const [qr, setQr] = useState('')
  const url = st.slug ? `${location.origin}/#/u/${st.slug}` : ''
  React.useEffect(() => { if (st.enabled && url) QRCode.toDataURL(url, { margin: 1, width: 320, color: { dark: '#0b1226', light: '#ffffff' } }).then(setQr).catch(() => setQr('')); else setQr('') }, [st.enabled, url])
  const save = async (patch: any) => { try { const r = await put('/profile/public', patch); setSt({ enabled: r.enabled, slug: r.slug, show_contact: r.show_contact, template: r.template, views: r.views }) } catch (e: any) { toast(e.message, 'bad') } }
  const copy = async () => { try { await navigator.clipboard.writeText(url); toast('Link copied', 'ok') } catch { window.prompt('Copy your link', url) } }
  return (
    <Card title="Share your CV with a link & QR code" icon={Share2}>
      <div className="stack">
        <Switch label="Public profile" hint="Anyone with the link can see your CV page Ã¢â‚¬â€ no account needed. Turn it off any time." checked={st.enabled} onChange={(e) => save({ enabled: e.target.checked })} />
        {st.enabled && url && (
          <div className="row wrap" style={{ gap: 20, alignItems: 'flex-start' }}>
            {qr && <img className="qr" src={qr} alt="QR code of your public CV link" />}
            <div className="grow stack-sm" style={{ minWidth: 220 }}>
              <div className="notice small" style={{ wordBreak: 'break-all' }}>{url}</div>
              <div className="row wrap"><Button type="button" size="sm" icon={Copy} onClick={copy}>Copy link</Button><a href={url} target="_blank" rel="noopener noreferrer"><Button type="button" size="sm" variant="soft" icon={ExternalLink}>Open</Button></a>
                <a href={`https://wa.me/?text=${encodeURIComponent('My CV: ' + url)}`} target="_blank" rel="noopener noreferrer"><Button type="button" size="sm" variant="soft">WhatsApp</Button></a>
                {qr && <a href={qr} download="my-cv-qr.png"><Button type="button" size="sm" variant="soft" icon={QrCode}>QR image</Button></a>}</div>
              <Switch label="Show my email and phone" hint="Off by default to protect your privacy." checked={st.show_contact} onChange={(e) => save({ show_contact: e.target.checked })} />
              <div className="field"><label>Page template</label><Chips options={(tpls.data?.templates || []).map((t: any) => [t.id, t.name] as [string, string])} value={st.template} onChange={(template) => save({ template })} /></div>
              <div className="xs faint">{st.views} view{st.views === 1 ? '' : 's'}</div>
            </div>
          </div>)}
      </div>
    </Card>
  )
}
