// Tiny WebAudio sounds (no audio files to ship): ringtone for incoming calls, ring-back for outgoing calls, soft pop for new messages.
let ctx: AudioContext | null = null
const ac = () => (ctx ||= new (window.AudioContext || (window as any).webkitAudioContext)())

function tone(freq: number, start: number, dur: number, gain = 0.08, type: OscillatorType = 'sine') {
  const c = ac(), o = c.createOscillator(), g = c.createGain()
  o.type = type; o.frequency.value = freq; o.connect(g); g.connect(c.destination)
  g.gain.setValueAtTime(0, c.currentTime + start); g.gain.linearRampToValueAtTime(gain, c.currentTime + start + 0.02); g.gain.linearRampToValueAtTime(0, c.currentTime + start + dur)
  o.start(c.currentTime + start); o.stop(c.currentTime + start + dur + 0.05)
}

/** Repeating ring pattern. Returns a stop() function. Silent (no error) if the browser blocks audio before a user gesture. */
export function startRing(kind: 'incoming' | 'outgoing'): () => void {
  let stopped = false, timer: number
  const once = () => {
    if (stopped) return
    try {
      if (ac().state === 'suspended') ac().resume()
      if (kind === 'incoming') { tone(880, 0, 0.18, 0.09); tone(660, 0.2, 0.18, 0.09); tone(880, 0.6, 0.18, 0.09); tone(660, 0.8, 0.18, 0.09) } else { tone(425, 0, 1.0, 0.05) }
    } catch { /* audio unavailable */ }
    if (kind === 'incoming' && navigator.vibrate) navigator.vibrate([350, 150, 350])
    timer = window.setTimeout(once, kind === 'incoming' ? 2200 : 3000)
  }
  once()
  return () => { stopped = true; clearTimeout(timer); navigator.vibrate?.(0) }
}

export function pop() { try { if (ac().state === 'suspended') ac().resume(); tone(740, 0, 0.09, 0.05); tone(990, 0.08, 0.1, 0.05) } catch { /* ignore */ } }
export function hangupTone() { try { tone(480, 0, 0.18, 0.06); tone(380, 0.2, 0.25, 0.06) } catch { /* ignore */ } }
