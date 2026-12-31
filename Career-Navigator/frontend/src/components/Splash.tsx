import React, { useEffect, useState } from 'react'

// Brand splash: pure CSS/React (no video) so it looks sharp on every phone and desktop, loads instantly and never stalls.
export default function Splash({ ready, onDone }: { ready: boolean; onDone: () => void }) {
  const [minTime, setMinTime] = useState(false)
  const [leaving, setLeaving] = useState(false)
  useEffect(() => { const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches; const id = setTimeout(() => setMinTime(true), reduced ? 500 : 2300); return () => clearTimeout(id) }, [])
  const finish = () => { if (leaving) return; setLeaving(true); setTimeout(onDone, 450) }
  useEffect(() => { if (ready && minTime) finish() }, [ready, minTime]) // eslint-disable-line
  return (
    <div className={`splash2 ${leaving ? 'leaving' : ''}`} onClick={finish} role="presentation">
      <div className="app-bg" />
      <div className="splash-stars" aria-hidden />
      <div className="splash-core">
        <div className="splash-ring"><div className="splash-glow" /><img src="/logo.png" alt="Career Navigator" /></div>
        <h1 className="grad-text splash-title">{'Career Navigator'.split('').map((c, i) => <span key={i} style={{ animationDelay: `${0.55 + i * 0.045}s` }}>{c === ' ' ? '\u00a0' : c}</span>)}</h1>
        <p className="splash-sub">Navigate your career</p>
        <div className="splash-bar" aria-hidden><i /></div>
      </div>
      <span className="splash-skip">Tap to skip</span>
    </div>
  )
}
