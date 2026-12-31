import React, { useState } from 'react'
import { Flag, Heart, MessageCircle, Send, Trash2 } from 'lucide-react'
import { ago, del, get, post } from '../api'
import { useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Avatar, Badge, Button, Card, Empty, ErrorBox, LoadView, PageHead } from '../components/ui'

export default function Community() {
  const { user, toast, isGuest, t } = useApp()
  const state = useLoad(() => get('/community'), [])
  const [text, setText] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const publish = async (e) => { e.preventDefault(); setBusy(true); setErr(''); try { await post('/community', { text }); setText(''); state.reload(true) } catch (x: any) { setErr(x.message) } finally { setBusy(false) } }
  return (
    <>
      <PageHead title={t('Community')} sub={t('Share wins, tips and questions with the Career Navigator community.')} />
      <div style={{ maxWidth: 760 }} className="stack">
        {!isGuest ? (
          <Card><form className="stack-sm" onSubmit={publish}><div className="row" style={{ alignItems: 'flex-start' }}><Avatar user={user} /><textarea className="textarea grow" rows={3} placeholder="Share something with the community…" value={text} onChange={(e) => setText(e.target.value)} maxLength={800} aria-label="New post" /></div>
            <ErrorBox>{err}</ErrorBox><div className="row between"><span className="xs faint">{text.length}/800</span><Button icon={Send} loading={busy} disabled={text.trim().length < 3}>Post</Button></div></form></Card>
        ) : <div className="notice">Create an account to post, like and comment.</div>}
        <LoadView state={state} empty={<Empty icon={MessageCircle} title="Be the first to post" />}>{(posts) => posts.map((p) => <Post key={p.id} post={p} reload={() => state.reload(true)} />)}</LoadView>
      </div>
    </>
  )
}

function Post({ post: p, reload }) {
  const { user, toast, isGuest } = useApp()
  const [open, setOpen] = useState(false), [comments, setComments] = useState<any>(null), [text, setText] = useState('')
  const load = () => get(`/community/${p.id}/comments`).then(setComments)
  const toggle = () => { setOpen(!open); if (!open) load() }
  const like = async () => { try { await post(`/community/${p.id}/like`); reload() } catch (e: any) { toast(e.message, 'bad') } }
  const send = async (e) => { e.preventDefault(); try { await post(`/community/${p.id}/comments`, { text }); setText(''); load(); reload() } catch (x: any) { toast(x.message, 'bad') } }
  const remove = async () => { if (!confirm('Delete this post?')) return; try { await del(`/community/${p.id}`); reload() } catch (e: any) { toast(e.message, 'bad') } }
  const flag = async () => { try { await post(`/community/${p.id}/flag`); toast('Thanks — our team will review it', 'ok') } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <Card>
      <div className="row" style={{ alignItems: 'flex-start' }}><Avatar user={p.author} /><div className="grow"><div className="row wrap" style={{ gap: 8 }}><b>{p.author.name}</b><Badge tone={p.author.role === 'mentor' ? 'violet' : p.author.role === 'recruiter' ? 'cyan' : ''}>{p.author.role}</Badge><span className="xs faint">{ago(p.created_at)}</span></div><p style={{ margin: '8px 0 12px', whiteSpace: 'pre-wrap' }}>{p.text}</p>
        <div className="row wrap" style={{ gap: 8 }}>
          <Button size="sm" variant={p.liked ? 'primary' : 'soft'} icon={Heart} disabled={isGuest} onClick={like}>{p.likes}</Button>
          <Button size="sm" variant="soft" icon={MessageCircle} onClick={toggle}>{p.comments}</Button>
          {!isGuest && p.author_id !== user.id && <Button size="sm" variant="soft" icon={Flag} onClick={flag} aria-label="Report post" />}
          {(p.author_id === user.id || user.role === 'administrator') && <Button size="sm" variant="danger" icon={Trash2} onClick={remove} aria-label="Delete post" />}
        </div></div></div>
      {open && <div className="stack-sm" style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid var(--border)' }}>
        {(comments || []).map((c) => <div key={c.id} className="row" style={{ alignItems: 'flex-start' }}><Avatar user={c.author} size="sm" /><div className="item grow" style={{ padding: '8px 12px' }}><div><b className="small">{c.author.name}</b> <span className="xs faint">{ago(c.created_at)}</span></div><div className="small">{c.text}</div></div></div>)}
        {!isGuest && <form className="row" onSubmit={send}><input className="input sm" placeholder="Write a comment…" value={text} onChange={(e) => setText(e.target.value)} maxLength={500} aria-label="Comment" /><Button size="sm" icon={Send} disabled={!text.trim()}>Send</Button></form>}
      </div>}
    </Card>
  )
}
