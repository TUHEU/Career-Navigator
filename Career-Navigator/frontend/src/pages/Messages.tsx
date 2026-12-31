import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ArrowLeft, Check, CheckCheck, CornerUpLeft, FileText, Image as ImageIcon, MapPin, MessageCircle, Mic, MoreHorizontal, Paperclip, Pencil, Phone, Reply, Send, Smile, Square, Trash2, Video, X } from 'lucide-react'
import { ago, api, del, get, patch, post } from '../api'
import { go, useInterval, useLoad } from '../hooks'
import { useApp } from '../ctx'
import { useRealtime } from '../realtime'
import { Avatar, Badge, Button, Empty, Loading, Modal, PageHead } from '../components/ui'

const REACTIONS = ['👍', '❤️', '😂', '😮', '😢', '🙏', '🎉', '🔥']
const EMOJIS = '😀 😁 😂 🤣 😊 😍 😘 😎 🤔 😅 😭 😡 👍 👎 👏 🙏 💪 🎉 🔥 ❤️ 💙 ✨ ✅ 📄 📞 💼 🚀 🎯 📚 ☕ 👋 🤝'.split(' ')
const hhmm = (iso: string) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
const dayLabel = (iso: string) => { const d = new Date(iso), t = new Date(); const diff = Math.round((new Date(t.toDateString()).getTime() - new Date(d.toDateString()).getTime()) / 864e5); return diff === 0 ? 'Today' : diff === 1 ? 'Yesterday' : d.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' }) }
const size = (n: number) => (n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`)
const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`

const OnlineDot = ({ on }: { on?: boolean }) => <i className={`dot ${on ? 'on' : ''}`} aria-label={on ? 'online' : 'offline'} />

export default function Messages({ param }: { param: string }) {
  const { refreshCounts, t } = useApp()
  const rt = useRealtime()
  const threads = useLoad(() => get('/threads'), [])
  useEffect(() => rt.subscribe((e) => { if (['message', 'message_updated', 'read', 'presence'].includes(e.type)) threads.reload(true) }), []) // eslint-disable-line
  useInterval(() => threads.reload(true), rt.status === 'open' ? 60000 : 8000)
  const list: any[] = threads.data || []
  const active = list.find((t) => t.id === param)
  return (
    <>
      <PageHead title={t('Messages')} sub={t('Chat, send photos and voice notes, and call people in real time.')}>
        <Badge tone={rt.status === 'open' ? 'ok' : 'warn'}>{rt.status === 'open' ? '● Live' : rt.status === 'connecting' ? 'Connecting…' : 'Reconnecting…'}</Badge>
      </PageHead>
      {threads.loading && !threads.data ? <Loading /> : list.length === 0 ? (
        <div className="card"><Empty icon={MessageCircle} title="No conversations yet">Conversations start when a mentor accepts your request, or when a recruiter contacts you.</Empty></div>
      ) : (
        <div className={`chat-shell ${active ? 'open' : ''}`}>
          <div className={`chat-list ${param ? 'hide' : ''}`}>
            <div className="scroll">{list.map((t) => (
              <div key={t.id} className={`item click ${t.id === param ? 'active' : ''}`} onClick={() => go('messages', t.id)}>
                <div style={{ position: 'relative' }}><Avatar user={t.other} /><OnlineDot on={rt.isOnline(t.other.id) || t.other.online} /></div>
                <div className="grow"><div className="row between"><b className="ellipsis">{t.other.name}</b><span className="xs faint">{t.last_message && ago(t.last_message.at)}</span></div>
                  <div className="small muted ellipsis">{rt.typing[t.id] ? <i style={{ color: 'var(--cyan)' }}>typing…</i> : t.last_message ? (t.last_message.mine ? 'You: ' : '') + t.last_message.text : 'Say hello 👋'}</div></div>
                {t.unread > 0 && <span className="badge cyan">{t.unread}</span>}
              </div>))}</div>
          </div>
          {active ? <Pane key={active.id} thread={active} onRead={() => { threads.reload(true); refreshCounts() }} /> : <div className={`chat-pane ${param ? '' : 'hide'}`}><Empty icon={MessageCircle} title="Select a conversation" /></div>}
        </div>
      )}
    </>
  )
}

function Pane({ thread, onRead }: { thread: any; onRead: () => void }) {
  const { user, toast } = useApp()
  const rt = useRealtime()
  const [msgs, setMsgs] = useState<any[] | null>(null), [otherRead, setOtherRead] = useState(''), [text, setText] = useState(''), [reply, setReply] = useState<any>(null), [editing, setEditing] = useState<any>(null)
  const [menu, setMenu] = useState<string | null>(null), [emoji, setEmoji] = useState(false), [attach, setAttach] = useState(false), [light, setLight] = useState<string | null>(null)
  const [rec, setRec] = useState<{ secs: number } | null>(null)
  const end = useRef<HTMLDivElement>(null), file = useRef<HTMLInputElement>(null), doc = useRef<HTMLInputElement>(null), recorder = useRef<{ mr: MediaRecorder; chunks: Blob[]; t0: number; cancel: boolean } | null>(null), lastTyping = useRef(0)
  const o = thread.other
  const markRead = useCallback(() => { post(`/threads/${thread.id}/read`).then(onRead).catch(() => {}) }, [thread.id]) // eslint-disable-line

  const load = useCallback(async () => {
    try { const r = await get(`/threads/${thread.id}/messages`); setMsgs(r.messages); setOtherRead(r.other_last_read || ''); markRead() } catch { setMsgs((m) => m || []) }
  }, [thread.id]) // eslint-disable-line
  useEffect(() => { load() }, [load])
  useEffect(() => { rt.setActiveThread(thread.id); return () => rt.setActiveThread(null) }, [thread.id]) // eslint-disable-line
  useEffect(() => rt.subscribe((e) => {
    if (e.type === 'message' && e.message.thread_id === thread.id) { setMsgs((m) => (m && !m.some((x) => x.id === e.message.id) ? [...m.filter((x) => !x.pending), ...[e.message]] : m)); if (e.message.sender_id !== user.id) markRead() }
    if (e.type === 'message_updated' && e.message.thread_id === thread.id) setMsgs((m) => m && m.map((x) => (x.id === e.message.id ? e.message : x)))
    if (e.type === 'read' && e.thread_id === thread.id && e.user_id !== user.id) setOtherRead(e.at)
  }), [thread.id]) // eslint-disable-line
  useInterval(() => { if (rt.status !== 'open') load() }, 3000)   // graceful fallback when the socket is down
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [msgs?.length, rt.typing[thread.id]])
  useEffect(() => { const close = () => { setMenu(null); setEmoji(false); setAttach(false) }; document.addEventListener('click', close); return () => document.removeEventListener('click', close) }, [])

  const withPending = (p: any) => { setMsgs((m) => [...(m || []), p]); return p.id }
  const settle = (tmpId: string, saved: any) => setMsgs((m) => (m ? (m.some((x) => x.id === saved.id) ? m.filter((x) => x.id !== tmpId) : m.map((x) => (x.id === tmpId ? saved : x))) : m))
  const fail = (tmpId: string, e: any) => { setMsgs((m) => m && m.filter((x) => x.id !== tmpId)); toast(e.message, 'bad') }

  const sendText = async (e?: React.FormEvent) => {
    e?.preventDefault(); const t = text.trim(); if (!t) return
    if (editing) { try { await patch(`/threads/${thread.id}/messages/${editing.id}`, { text: t }); setEditing(null); setText('') } catch (x: any) { toast(x.message, 'bad') } return }
    setText(''); const r = reply; setReply(null)
    const tmp = withPending({ id: 'tmp' + Date.now(), sender_id: user.id, kind: 'text', text: t, reply_to: r && { sender_name: r.sender_id === user.id ? 'You' : o.name, text: r.text || r.kind }, created_at: new Date().toISOString(), pending: true, reactions: {} })
    try { settle(tmp, await post(`/threads/${thread.id}/messages`, { text: t, reply_to: r?.id })) } catch (x: any) { fail(tmp, x); setText(t) }
  }
  const upload = async (f: File | Blob, name: string, duration = 0) => {
    const form = new FormData(); form.append('file', f, name); form.append('duration', String(duration)); if (reply) form.append('reply_to', reply.id)
    const tmp = withPending({ id: 'tmp' + Date.now(), sender_id: user.id, kind: 'uploading', text: 'Sending…', created_at: new Date().toISOString(), pending: true, reactions: {} }); setReply(null)
    try { settle(tmp, await api(`/threads/${thread.id}/media`, { method: 'POST', form })) } catch (x: any) { fail(tmp, x) }
  }
  const sendLocation = () => {
    if (!navigator.geolocation) { toast('Location is not available on this device.', 'bad'); return }
    navigator.geolocation.getCurrentPosition(async (p) => { try { await post(`/threads/${thread.id}/messages`, { location: { lat: p.coords.latitude, lon: p.coords.longitude, label: 'My location' } }) } catch (x: any) { toast(x.message, 'bad') } },
      () => toast('Allow location access to share where you are.', 'bad'), { enableHighAccuracy: true, timeout: 10000 })
  }
  const startRec = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'].find((m) => (window as any).MediaRecorder?.isTypeSupported?.(m)) || ''
      const mr = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined), st = { mr, chunks: [] as Blob[], t0: Date.now(), cancel: false }
      recorder.current = st
      mr.ondataavailable = (ev) => ev.data.size && st.chunks.push(ev.data)
      mr.onstop = () => { stream.getTracks().forEach((t) => t.stop()); setRec(null); if (!st.cancel && st.chunks.length) { const secs = (Date.now() - st.t0) / 1000; if (secs < 0.6) return; const type = mr.mimeType.split(';')[0] || 'audio/webm'; upload(new Blob(st.chunks, { type }), `voice.${type.includes('mp4') ? 'm4a' : 'webm'}`, secs) } }
      mr.start(250); setRec({ secs: 0 })
    } catch { toast('Microphone access is needed to record a voice note.', 'bad') }
  }
  useEffect(() => { if (!rec) return; const t = setInterval(() => setRec({ secs: (Date.now() - (recorder.current?.t0 || Date.now())) / 1000 }), 250); return () => clearInterval(t) }, [!!rec]) // eslint-disable-line
  const stopRec = (cancel = false) => { if (recorder.current) { recorder.current.cancel = cancel; recorder.current.mr.state !== 'inactive' && recorder.current.mr.stop() } }
  useEffect(() => () => { if (recorder.current?.mr.state === 'recording') { recorder.current.cancel = true; recorder.current.mr.stop() } }, [])

  const onType = (v: string) => { setText(v); if (v && Date.now() - lastTyping.current > 2000) { lastTyping.current = Date.now(); rt.send({ type: 'typing', thread_id: thread.id }) } }
  const react = (m: any, emoji: string) => post(`/threads/${thread.id}/messages/${m.id}/react`, { emoji }).catch((x) => toast(x.message, 'bad'))
  const remove = async (m: any) => { if (!confirm('Delete this message for everyone?')) return; try { await del(`/threads/${thread.id}/messages/${m.id}`) } catch (x: any) { toast(x.message, 'bad') } }
  const canEdit = (m: any) => m.sender_id === user.id && m.kind === 'text' && Date.now() - new Date(m.created_at).getTime() < 300000
  const call = (video: boolean) => rt.startCall(thread.id, { id: o.id, name: o.name, picture: o.picture, role: o.role }, video)
  const typingNow = rt.typing[thread.id]
  const online = rt.isOnline(o.id) || o.online

  const rows = useMemo(() => { const out: any[] = []; let last = ''; (msgs || []).forEach((m) => { const d = new Date(m.created_at).toDateString(); if (d !== last) { out.push({ sep: dayLabel(m.created_at), id: 'sep' + d }); last = d } out.push(m) }); return out }, [msgs])

  const Body = ({ m }: { m: any }) => {
    if (m.kind === 'uploading') return <span className="muted">Sending…</span>
    if (m.deleted) return <i className="muted">🚫 This message was deleted</i>
    return (
      <>
        {m.reply_to && <div className="quote"><b>{m.reply_to.sender_name}</b><span>{m.reply_to.text}</span></div>}
        {m.kind === 'image' && <img className="chat-img" src={m.media.url} alt={m.media.name} loading="lazy" onClick={() => setLight(m.media.url)} />}
        {m.kind === 'video' && <video className="chat-img" src={m.media.url} controls playsInline preload="metadata" />}
        {m.kind === 'audio' && <div className="voice"><audio src={m.media.url} controls preload="metadata" /><span className="xs">{mmss(m.media.duration || 0)}</span></div>}
        {m.kind === 'file' && <a className="file-card" href={m.media.url} download={m.media.name}><FileText size={22} /><span><b>{m.media.name}</b><small>{size(m.media.size)}</small></span></a>}
        {m.kind === 'location' && <a className="file-card" href={`https://www.openstreetmap.org/?mlat=${m.location.lat}&mlon=${m.location.lon}#map=16/${m.location.lat}/${m.location.lon}`} target="_blank" rel="noopener noreferrer"><MapPin size={22} /><span><b>{m.location.label}</b><small>{m.location.lat}, {m.location.lon} · open map</small></span></a>}
        {m.text && <div>{m.text}{m.edited_at && <small className="muted"> (edited)</small>}</div>}
      </>
    )
  }

  return (
    <div className="chat-pane">
      <div className="chat-head">
        <button className="icon-btn menu-btn" aria-label="Back to conversations" onClick={() => go('messages')}><ArrowLeft size={18} /></button>
        <div style={{ position: 'relative' }}><Avatar user={o} /><OnlineDot on={online} /></div>
        <div className="grow"><b>{o.name}</b><div className="xs muted">{typingNow ? <span style={{ color: 'var(--cyan)' }}>typing…</span> : online ? 'Online' : o.title || o.headline || 'Offline'}</div></div>
        <button className="icon-btn" aria-label="Voice call" title="Voice call" onClick={() => call(false)}><Phone size={18} /></button>
        <button className="icon-btn" aria-label="Video call" title="Video call" onClick={() => call(true)}><Video size={18} /></button>
      </div>
      <div className="chat-msgs" aria-live="polite">
        {!msgs ? <Loading /> : msgs.length === 0 ? <Empty icon={MessageCircle} title="No messages yet">Say hello — or start a call.</Empty> : rows.map((m) => {
          if (m.sep) return <div key={m.id} className="day-sep"><span>{m.sep}</span></div>
          if (m.kind === 'call') return <div key={m.id} className="call-pill">{m.call.video ? <Video size={14} /> : <Phone size={14} />}{m.sender_id === user.id ? 'Outgoing' : 'Incoming'} {m.call.video ? 'video' : 'voice'} call · {({ missed: 'Missed', declined: 'Declined', cancelled: 'Cancelled' } as any)[m.call.status] || mmss(m.call.duration || 0)} · {hhmm(m.created_at)} <button className="link-btn" onClick={() => call(m.call.video)}>Call back</button></div>
          const mine = m.sender_id === user.id, read = otherRead && otherRead >= m.created_at
          return (
            <div key={m.id} className={`msg-row ${mine ? 'mine' : ''}`}>
              <div className={`bubble ${mine ? 'mine' : ''} ${m.deleted ? 'gone' : ''}`} style={{ opacity: m.pending ? .6 : 1 }}>
                <Body m={m} />
                {Object.keys(m.reactions || {}).length > 0 && <div className="reacts">{Object.entries(m.reactions as Record<string, string[]>).map(([e, u]) => <button key={e} className={u.includes(user.id) ? 'me' : ''} onClick={() => react(m, e)}>{e} {u.length}</button>)}</div>}
                <small>{hhmm(m.created_at)}{mine && !m.pending && (read ? <CheckCheck size={14} style={{ color: '#7df9ff', verticalAlign: -3, marginLeft: 4 }} aria-label="Read" /> : <Check size={14} style={{ verticalAlign: -3, marginLeft: 4 }} aria-label="Sent" />)}</small>
              </div>
              {!m.deleted && !m.pending && (
                <div className="msg-menu" onClick={(e) => e.stopPropagation()}>
                  <button className="icon-btn" aria-label="Message options" onClick={() => setMenu(menu === m.id ? null : m.id)}><MoreHorizontal size={16} /></button>
                  {menu === m.id && (
                    <div className="menu pop">
                      <div className="react-row">{REACTIONS.map((e) => <button key={e} onClick={() => { react(m, e); setMenu(null) }}>{e}</button>)}</div>
                      <button onClick={() => { setReply(m); setMenu(null) }}><Reply size={16} />Reply</button>
                      {m.text && <button onClick={() => { navigator.clipboard?.writeText(m.text); setMenu(null); toast('Copied') }}><FileText size={16} />Copy text</button>}
                      {canEdit(m) && <button onClick={() => { setEditing(m); setText(m.text); setMenu(null) }}><Pencil size={16} />Edit</button>}
                      {mine && <button onClick={() => { setMenu(null); remove(m) }} style={{ color: 'var(--bad)' }}><Trash2 size={16} />Delete</button>}
                    </div>)}
                </div>)}
            </div>
          )
        })}
        {typingNow && <div className="bubble typing-b"><span className="dot-typing"><i /><i /><i /></span></div>}
        <div ref={end} />
      </div>
      {(reply || editing) && <div className="reply-bar"><CornerUpLeft size={16} /><div className="grow ellipsis small">{editing ? <b>Editing message</b> : <><b>{reply.sender_id === user.id ? 'You' : o.name}</b> · {reply.text || reply.kind}</>}</div><button className="icon-btn" style={{ width: 30, height: 30 }} aria-label="Cancel" onClick={() => { setReply(null); setEditing(null); setText('') }}><X size={15} /></button></div>}
      {rec ? (
        <div className="chat-input rec"><span className="rec-dot" /><b>{mmss(rec.secs)}</b><span className="muted small grow">Recording voice note…</span>
          <button className="icon-btn" aria-label="Cancel recording" onClick={() => stopRec(true)}><Trash2 size={18} /></button>
          <Button icon={Send} onClick={() => stopRec(false)}>Send</Button></div>
      ) : (
        <form className="chat-input" onSubmit={sendText} onClick={(e) => e.stopPropagation()}>
          <div style={{ position: 'relative' }}>
            <button type="button" className="icon-btn" aria-label="Attach" onClick={() => { setAttach(!attach); setEmoji(false) }}><Paperclip size={18} /></button>
            {attach && <div className="menu pop up"><button type="button" onClick={() => file.current?.click()}><ImageIcon size={17} />Photo or video</button><button type="button" onClick={() => doc.current?.click()}><FileText size={17} />Document (PDF, Word)</button><button type="button" onClick={() => { sendLocation(); setAttach(false) }}><MapPin size={17} />My location</button></div>}
            <input ref={file} hidden type="file" accept="image/*,video/*" onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f, f.name); e.target.value = '' }} />
            <input ref={doc} hidden type="file" accept=".pdf,.docx,.txt,application/pdf" onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f, f.name); e.target.value = '' }} />
          </div>
          <div style={{ position: 'relative' }}>
            <button type="button" className="icon-btn" aria-label="Emoji" onClick={() => { setEmoji(!emoji); setAttach(false) }}><Smile size={18} /></button>
            {emoji && <div className="menu pop up emoji-grid">{EMOJIS.map((e) => <button key={e} type="button" onClick={() => setText((t) => t + e)}>{e}</button>)}</div>}
          </div>
          <input className="input" placeholder={editing ? 'Edit your message…' : 'Type a message…'} value={text} onChange={(e) => onType(e.target.value)} maxLength={2000} aria-label="Message" />
          {text.trim() ? <Button icon={Send} aria-label="Send">Send</Button> : <button type="button" className="icon-btn mic" aria-label="Record voice note" onClick={startRec}><Mic size={19} /></button>}
        </form>
      )}
      {light && <Modal title="Photo" wide onClose={() => setLight(null)}><img src={light} alt="" style={{ width: '100%', borderRadius: 14 }} /></Modal>}
    </div>
  )
}
