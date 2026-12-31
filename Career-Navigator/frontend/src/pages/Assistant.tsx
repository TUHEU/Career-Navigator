import React, { useEffect, useRef, useState } from 'react'
import { Bot, Send, Sparkles, Trash2 } from 'lucide-react'
import { del, get, post } from '../api'
import { go } from '../hooks'
import { useApp } from '../ctx'
import { Badge, Button, Loading, PageHead } from '../components/ui'

const STARTERS = ['What career fits my skills?', 'How do I improve my CV?', 'Find internships for me', 'How can I become a backend developer?', 'Help me prepare for an interview', 'Make me a 6 week study plan']

export default function Assistant() {
  const { user, toast, t } = useApp()
  const [msgs, setMsgs] = useState<any>(null), [text, setText] = useState(''), [busy, setBusy] = useState(false), [ai, setAi] = useState<any>(null)
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { get('/ai/history').then(setMsgs).catch(() => setMsgs([])); get('/ai/status').then(setAi).catch(() => setAi({ unavailable: true })) }, [])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [msgs?.length, busy])

  const send = async (t?: string) => {
    const message = (t ?? text).trim(); if (!message || busy) return
    setText(''); setBusy(true); setMsgs((m) => [...m, { id: 'u' + Date.now(), role: 'user', text: message }])
    try { const r = await post('/ai/chat', { message }); setMsgs((m) => [...m, { id: 'a' + Date.now(), role: 'assistant', text: r.reply, actions: r.actions, suggestions: r.suggestions, source: r.source }]) }
    catch (e: any) { toast(e.message, 'bad'); setMsgs((m) => [...m, { id: 'e' + Date.now(), role: 'assistant', text: `⚠️ ${e.message}`, suggestions: [] }]) } finally { setBusy(false) }
  }
  const clear = async () => { await del('/ai/history'); setMsgs([]) }
  if (!msgs) return <Loading />
  const lastSuggestions = [...msgs].reverse().find((m) => m.role === 'assistant')?.suggestions
  return (
    <>
      <PageHead title={t('AI Assistant')} sub={t('Ask about careers, CVs, interviews, jobs, mentors — or how to use the app.')}>
        <Badge tone={ai?.unavailable ? 'warn' : ai?.online ? 'ok' : 'cyan'} icon={Sparkles}>{!ai ? 'Checking assistant…' : ai.unavailable ? 'Assistant unavailable' : ai.online ? `Connected · ${ai.provider} · ${ai.model}` : 'Local offline assistant'}</Badge>
        {msgs.length > 0 && <Button variant="soft" size="sm" icon={Trash2} onClick={clear}>{t('Clear')}</Button>}
      </PageHead>
      <div className="chat-pane" style={{ height: 'calc(100vh - 210px)', minHeight: 480 }}>
        <div className="chat-msgs" aria-live="polite">
          {msgs.length === 0 && (
            <div className="stack" style={{ margin: 'auto', textAlign: 'center', justifyItems: 'center', maxWidth: 520 }}>
              <img src="/logo.png" alt="" style={{ width: 84, borderRadius: '50%', boxShadow: '0 0 36px var(--glow)' }} /><h2 className="grad-text">{t('Hi')} {user.name.split(' ')[0]}, {t('how can I help?')}</h2>
              <div className="chips" style={{ justifyContent: 'center' }}>{STARTERS.map((s) => <button key={s} className="chip" onClick={() => send(t(s))}>{t(s)}</button>)}</div>
            </div>)}
          {msgs.map((m) => (
            <div key={m.id} className={`bubble ${m.role === 'user' ? 'mine' : ''}`}>{m.text}
              {m.actions?.length > 0 && <div className="assistant-actions">{m.actions.map((a) => <Button key={a.page + a.label} size="sm" variant="ghost" onClick={() => go(a.page)}>{a.label}</Button>)}</div>}
              {m.role === 'assistant' && m.source && m.source !== 'career-engine' && <div className="src">via {m.source}</div>}</div>))}
          {busy && <div className="bubble"><span className="dot-typing"><i /><i /><i /></span></div>}
          <div ref={end} />
        </div>
        {!busy && lastSuggestions?.length > 0 && <div className="chips" style={{ padding: '0 16px 10px' }}>{lastSuggestions.map((s) => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}</div>}
        <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send() }}><input className="input" placeholder={t('Ask your career assistant…')} value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} aria-label={t('Message')} /><Button icon={Send} loading={busy} disabled={!text.trim()}>{t('Send')}</Button></form>
      </div>
      <p className="xs faint" style={{ marginTop: 10 }}>AI answers can be wrong. Check important details, and never share passwords or ID numbers in chat.</p>
    </>
  )
}
