import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { get } from './api'
import { useApp } from './ctx'
import { go } from './hooks'
import { hangupTone, pop, startRing } from './sound'

export interface Peer { id: string; name: string; picture?: string; role?: string }
export interface CallState { id?: string; threadId: string; peer: Peer; video: boolean; direction: 'out' | 'in'; phase: 'calling' | 'ringing' | 'connecting' | 'active' | 'ended'; startedAt?: number; note?: string }
type Handler = (event: any) => void

interface Realtime {
  status: 'connecting' | 'open' | 'closed'
  isOnline: (userId?: string) => boolean
  subscribe: (fn: Handler) => () => void
  send: (msg: object) => void
  typing: Record<string, { name: string; at: number }>
  setActiveThread: (id: string | null) => void
  call: CallState | null
  localStream: MediaStream | null
  remoteStream: MediaStream | null
  muted: boolean; camOff: boolean; sharing: boolean
  startCall: (threadId: string, peer: Peer, video: boolean) => void
  acceptCall: () => void
  declineCall: () => void
  hangup: () => void
  toggleMute: () => void; toggleCam: () => void; toggleShare: () => void
}
const Ctx = createContext<Realtime | null>(null)
export const useRealtime = () => useContext(Ctx) as Realtime

const WS_PATH = '/api/ws'

export function RealtimeProvider({ children }: { children: React.ReactNode }) {
  const { user, toast, refreshCounts } = useApp()
  const [status, setStatus] = useState<Realtime['status']>('connecting')
  const [online, setOnline] = useState<Set<string>>(new Set())
  const [typing, setTyping] = useState<Record<string, { name: string; at: number }>>({})
  const [call, setCall] = useState<CallState | null>(null)
  const [localStream, setLocalStream] = useState<MediaStream | null>(null)
  const [remoteStream, setRemoteStream] = useState<MediaStream | null>(null)
  const [muted, setMuted] = useState(false), [camOff, setCamOff] = useState(false), [sharing, setSharing] = useState(false)

  const ws = useRef<WebSocket | null>(null), handlers = useRef(new Set<Handler>()), activeThread = useRef<string | null>(null)
  const callRef = useRef<CallState | null>(null), pc = useRef<RTCPeerConnection | null>(null), local = useRef<MediaStream | null>(null), pendingIce = useRef<any[]>([])
  const stopRing = useRef<(() => void) | null>(null), screen = useRef<MediaStream | null>(null), camTrack = useRef<MediaStreamTrack | null>(null)
  callRef.current = call
  const userId = user && user.role !== 'guest' ? user.id : undefined   // guests have no live features

  const send = useCallback((msg: object) => { if (ws.current?.readyState === WebSocket.OPEN) ws.current.send(JSON.stringify(msg)) }, [])
  const subscribe = useCallback((fn: Handler) => { handlers.current.add(fn); return () => { handlers.current.delete(fn) } }, [])
  const setActiveThread = useCallback((id: string | null) => { activeThread.current = id }, [])

  // ------------------------------------------------------------------ call plumbing
  const ring = (kind: 'incoming' | 'outgoing' | null) => { stopRing.current?.(); stopRing.current = kind ? startRing(kind) : null }
  const cleanupMedia = useCallback(() => {
    pc.current?.close(); pc.current = null; pendingIce.current = []
    local.current?.getTracks().forEach((t) => t.stop()); screen.current?.getTracks().forEach((t) => t.stop())
    local.current = null; screen.current = null; camTrack.current = null
    setLocalStream(null); setRemoteStream(null); setMuted(false); setCamOff(false); setSharing(false)
  }, [])
  const finishCall = useCallback((note?: string) => {
    ring(null); cleanupMedia()
    if (callRef.current) { hangupTone(); setCall((c) => (c ? { ...c, phase: 'ended', note } : c)); setTimeout(() => setCall((c) => (c && c.phase === 'ended' ? null : c)), 1800) }
  }, [cleanupMedia])

  async function acquireMedia(video: boolean): Promise<{ stream: MediaStream; video: boolean }> {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('Calls need a secure connection (HTTPS) and a browser with microphone access.')
    const audio = { echoCancellation: true, noiseSuppression: true, autoGainControl: true }
    try { return { stream: await navigator.mediaDevices.getUserMedia({ audio, video: video ? { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } } : false }), video } }
    catch (e: any) {
      if (video) { try { return { stream: await navigator.mediaDevices.getUserMedia({ audio, video: false }), video: false } } catch { /* fall through */ } }
      throw new Error(e?.name === 'NotAllowedError' ? 'Microphone/camera permission was denied. Allow access in your browser settings and try again.' : 'No microphone was found on this device.')
    }
  }

  async function makePeer(callId: string, initiator: boolean) {
    const cfg = await get('/rtc/config').catch(() => ({ iceServers: [{ urls: ['stun:stun.l.google.com:19302'] }] }))
    const p = new RTCPeerConnection({ iceServers: cfg.iceServers })
    pc.current = p; (window as any).__cnPeer = p   // handy for debugging connectivity in the browser console
    local.current?.getTracks().forEach((t) => p.addTrack(t, local.current!))
    camTrack.current = local.current?.getVideoTracks()[0] || null
    const remote = new MediaStream(); setRemoteStream(remote)
    p.ontrack = (e) => { e.streams[0]?.getTracks().forEach((t) => { if (!remote.getTracks().includes(t)) remote.addTrack(t) }); setRemoteStream(new MediaStream(remote.getTracks())) }
    p.onicecandidate = (e) => { if (e.candidate) send({ type: 'call_signal', call_id: callId, data: { candidate: e.candidate } }) }
    p.onconnectionstatechange = () => {
      if (p.connectionState === 'connected') setCall((c) => (c && c.phase !== 'ended' ? { ...c, phase: 'active', startedAt: c.startedAt || Date.now() } : c))
      if (p.connectionState === 'failed') { toast('The call connection failed. Check your network (a TURN server may be needed).', 'bad'); send({ type: 'call_end', call_id: callId }) }
    }
    if (initiator) { const offer = await p.createOffer(); await p.setLocalDescription(offer); send({ type: 'call_signal', call_id: callId, data: { sdp: p.localDescription } }) }
    return p
  }

  async function onSignal(data: any, callId: string) {
    const p = pc.current
    if (!p) { pendingIce.current.push({ data, callId }); return }
    if (data.sdp) {
      await p.setRemoteDescription(new RTCSessionDescription(data.sdp))
      for (const q of pendingIce.current.splice(0)) await p.addIceCandidate(new RTCIceCandidate(q.data.candidate)).catch(() => {})
      if (data.sdp.type === 'offer') { const answer = await p.createAnswer(); await p.setLocalDescription(answer); send({ type: 'call_signal', call_id: callId, data: { sdp: p.localDescription } }) }
    } else if (data.candidate) {
      if (p.remoteDescription) await p.addIceCandidate(new RTCIceCandidate(data.candidate)).catch(() => {})
      else pendingIce.current.push({ data, callId })
    }
  }

  // ------------------------------------------------------------------ public call actions
  const startCall = useCallback(async (threadId: string, peer: Peer, video: boolean) => {
    if (callRef.current) return
    try {
      setCall({ threadId, peer, video, direction: 'out', phase: 'calling' })
      const m = await acquireMedia(video); local.current = m.stream; setLocalStream(m.stream)
      setCall((c) => (c ? { ...c, video: m.video } : c))
      ring('outgoing'); send({ type: 'call_invite', thread_id: threadId, video: m.video })
    } catch (e: any) { cleanupMedia(); setCall(null); toast(e.message, 'bad') }
  }, [send, toast, cleanupMedia])

  const acceptCall = useCallback(async () => {
    const c = callRef.current
    if (!c || c.direction !== 'in' || !c.id) return
    ring(null)
    try {
      setCall({ ...c, phase: 'connecting' })
      const m = await acquireMedia(c.video); local.current = m.stream; setLocalStream(m.stream)
      await makePeer(c.id, false)
      send({ type: 'call_accept', call_id: c.id })
      for (const q of pendingIce.current.splice(0)) await onSignal(q.data, q.callId)
    } catch (e: any) { toast(e.message, 'bad'); send({ type: 'call_decline', call_id: c.id }); cleanupMedia(); setCall(null) }
  }, [send, toast, cleanupMedia]) // eslint-disable-line

  const declineCall = useCallback(() => { const c = callRef.current; if (c?.id) send({ type: 'call_decline', call_id: c.id }); ring(null); cleanupMedia(); setCall(null) }, [send, cleanupMedia])
  const hangup = useCallback(() => {
    const c = callRef.current; if (!c) return
    if (c.id) send({ type: c.direction === 'out' && c.phase !== 'active' && c.phase !== 'connecting' ? 'call_cancel' : 'call_end', call_id: c.id })
    finishCall(); if (!c.id) setCall(null)
  }, [send, finishCall])
  const toggleMute = useCallback(() => { const t = local.current?.getAudioTracks()[0]; if (t) { t.enabled = !t.enabled; setMuted(!t.enabled) } }, [])
  const toggleCam = useCallback(() => { const t = local.current?.getVideoTracks()[0]; if (t) { t.enabled = !t.enabled; setCamOff(!t.enabled) } }, [])
  const toggleShare = useCallback(async () => {
    const sender = pc.current?.getSenders().find((s) => s.track?.kind === 'video')
    if (!sender) { toast('Screen sharing is available during video calls.'); return }
    if (screen.current) { await sender.replaceTrack(camTrack.current); screen.current.getTracks().forEach((t) => t.stop()); screen.current = null; setSharing(false); return }
    try {
      const s = await (navigator.mediaDevices as any).getDisplayMedia({ video: true }); screen.current = s
      const track = s.getVideoTracks()[0]; await sender.replaceTrack(track); setSharing(true)
      track.onended = async () => { await sender.replaceTrack(camTrack.current); screen.current = null; setSharing(false) }
    } catch { /* user cancelled the picker */ }
  }, [toast])

  // ------------------------------------------------------------------ socket lifecycle
  useEffect(() => {
    if (!userId) return
    let closed = false, retry = 0, ping: number, reconnect: number
    const connect = () => {
      setStatus('connecting')
      const url = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${WS_PATH}`
      const sock = new WebSocket(url); ws.current = sock
      sock.onopen = () => { retry = 0; setStatus('open'); ping = window.setInterval(() => sock.readyState === 1 && sock.send('{"type":"ping"}'), 25000) }
      sock.onclose = () => { clearInterval(ping); setStatus('closed'); if (!closed) { reconnect = window.setTimeout(connect, Math.min(15000, 1000 * 2 ** retry++)) } }
      sock.onmessage = (ev) => {
        let e: any; try { e = JSON.parse(ev.data) } catch { return }
        switch (e.type) {
          case 'hello': setOnline(new Set(e.online)); break
          case 'presence': setOnline((s) => { const n = new Set(s); e.online ? n.add(e.user_id) : n.delete(e.user_id); return n }); break
          case 'typing': setTyping((t) => ({ ...t, [e.thread_id]: { name: e.name, at: Date.now() } })); break
          case 'message':
            setTyping((t) => { const n = { ...t }; delete n[e.message.thread_id]; return n })
            if (e.message.sender_id !== userId && e.message.kind !== 'call') {
              refreshCounts()
              if (activeThread.current !== e.message.thread_id || document.hidden) { pop(); toast('💬 New message', ''); }
            } else if (e.message.kind === 'call') refreshCounts()
            break
          case 'call_incoming':
            if (callRef.current) break
            setCall({ id: e.call_id, threadId: e.thread_id, peer: e.from, video: e.video, direction: 'in', phase: 'ringing' }); ring('incoming')
            document.title = `📞 ${e.from.name} is calling…`
            break
          case 'call_ringing': if (!callRef.current) { send({ type: 'call_cancel', call_id: e.call_id }); break } setCall((c) => (c ? { ...c, id: e.call_id, phase: 'ringing' } : c)); break
          case 'call_accepted':
            setCall((c) => (c ? { ...c, phase: 'connecting' } : c)); ring(null)
            makePeer(e.call_id, true).catch(() => { toast('Could not start the call.', 'bad'); send({ type: 'call_end', call_id: e.call_id }) })
            break
          case 'call_handled': break
          case 'call_signal': onSignal(e.data, e.call_id).catch(() => {}); break
          case 'call_ended': {
            const note = ({ declined: 'Call declined', missed: 'No answer', cancelled: 'Call cancelled', ended: `Call ended${e.duration ? ` · ${Math.floor(e.duration / 60)}:${String(e.duration % 60).padStart(2, '0')}` : ''}` } as Record<string, string>)[e.status]
            finishCall(note); break
          }
          case 'call_failed': ring(null); cleanupMedia(); setCall(null); toast(e.detail || 'The call could not be placed.', 'bad'); break
        }
        handlers.current.forEach((h) => h(e))
      }
    }
    connect()
    const sweep = window.setInterval(() => setTyping((t) => { const now = Date.now(), n = Object.fromEntries(Object.entries(t).filter(([, v]) => now - v.at < 4000)); return Object.keys(n).length === Object.keys(t).length ? t : n }), 1500)
    return () => { closed = true; clearInterval(ping); clearInterval(sweep); clearTimeout(reconnect); ws.current?.close(); ring(null); cleanupMedia() }
  }, [userId]) // eslint-disable-line
  useEffect(() => { if (!call || call.phase === 'ended') document.title = 'Career Navigator' }, [call])

  const value = useMemo<Realtime>(() => ({
    status, isOnline: (id) => !!id && online.has(id), subscribe, send, typing, setActiveThread, call, localStream, remoteStream, muted, camOff, sharing,
    startCall, acceptCall, declineCall, hangup, toggleMute, toggleCam, toggleShare,
  }), [status, online, subscribe, send, typing, setActiveThread, call, localStream, remoteStream, muted, camOff, sharing, startCall, acceptCall, declineCall, hangup, toggleMute, toggleCam, toggleShare])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
