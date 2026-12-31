import React, { useEffect, useRef, useState } from 'react'
import { Camera, CameraOff, Mic, MicOff, MonitorUp, Phone, PhoneOff, Video } from 'lucide-react'
import { useRealtime } from '../realtime'
import { Avatar } from './ui'

function useStream(ref: React.RefObject<HTMLVideoElement | HTMLAudioElement>, stream: MediaStream | null) {
  useEffect(() => { const el = ref.current; if (el && el.srcObject !== stream) { el.srcObject = stream; if (stream) el.play?.().catch(() => {}) } }, [stream, ref])
}
const mmss = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

/** Global call UI: incoming-call sheet, outgoing ring, and the in-call screen. Mounted once for the whole signed-in app. */
export default function CallLayer() {
  const rt = useRealtime()
  const { call } = rt
  const remote = useRef<HTMLVideoElement>(null), mine = useRef<HTMLVideoElement>(null)
  useStream(remote, rt.remoteStream); useStream(mine, rt.localStream)
  const [secs, setSecs] = useState(0)
  useEffect(() => {
    if (call?.phase !== 'active' || !call.startedAt) { setSecs(0); return }
    const t = window.setInterval(() => setSecs(Math.floor((Date.now() - call.startedAt!) / 1000)), 500); return () => clearInterval(t)
  }, [call?.phase, call?.startedAt])
  if (!call) return null

  if (call.direction === 'in' && call.phase === 'ringing') return (
    <div className="call-incoming" role="alertdialog" aria-label={`Incoming ${call.video ? 'video' : 'voice'} call from ${call.peer.name}`}>
      <div className="call-pulse"><Avatar name={call.peer.name} picture={call.peer.picture} size="xl" /></div>
      <h2>{call.peer.name}</h2><p className="muted">{call.video ? 'Incoming video call' : 'Incoming voice call'}{call.peer.role ? ` · ${call.peer.role}` : ''}</p>
      <div className="call-actions">
        <button className="call-btn red" onClick={rt.declineCall} aria-label="Decline"><PhoneOff size={26} /></button>
        <button className="call-btn green" onClick={rt.acceptCall} aria-label="Accept">{call.video ? <Video size={26} /> : <Phone size={26} />}</button>
      </div>
    </div>
  )

  const live = call.phase === 'active'
  const status = call.phase === 'ended' ? call.note || 'Call ended' : live ? mmss(secs) : call.phase === 'ringing' ? 'Ringing…' : call.phase === 'connecting' ? 'Connecting…' : 'Calling…'
  const showRemoteVideo = live && !!rt.remoteStream?.getVideoTracks().length
  return (
    <div className="call-screen" role="dialog" aria-label={`Call with ${call.peer.name}`}>
      <video ref={remote} className={`call-remote ${showRemoteVideo ? '' : 'hidden'}`} autoPlay playsInline />
      {!showRemoteVideo && <div className="call-center"><div className={call.phase === 'active' ? '' : 'call-pulse'}><Avatar name={call.peer.name} picture={call.peer.picture} size="xl" /></div><h2>{call.peer.name}</h2><p className="muted">{status}</p></div>}
      {showRemoteVideo && <div className="call-top"><b>{call.peer.name}</b><span>{status}</span></div>}
      {call.video && rt.localStream?.getVideoTracks().length ? <video ref={mine} className={`call-local ${rt.camOff ? 'off' : ''}`} autoPlay playsInline muted /> : null}
      {call.phase !== 'ended' && (
        <div className="call-controls">
          <button className={`call-btn ${rt.muted ? 'on' : ''}`} onClick={rt.toggleMute} aria-label={rt.muted ? 'Unmute' : 'Mute'} aria-pressed={rt.muted}>{rt.muted ? <MicOff size={22} /> : <Mic size={22} />}</button>
          {call.video && <button className={`call-btn ${rt.camOff ? 'on' : ''}`} onClick={rt.toggleCam} aria-label={rt.camOff ? 'Turn camera on' : 'Turn camera off'} aria-pressed={rt.camOff}>{rt.camOff ? <CameraOff size={22} /> : <Camera size={22} />}</button>}
          {call.video && live && <button className={`call-btn ${rt.sharing ? 'on' : ''}`} onClick={rt.toggleShare} aria-label="Share screen" aria-pressed={rt.sharing}><MonitorUp size={22} /></button>}
          <button className="call-btn red" onClick={rt.hangup} aria-label="Hang up"><PhoneOff size={24} /></button>
        </div>
      )}
    </div>
  )
}
