import React, { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, Globe, Clock, CloudRain, Compass, Download, HeartPulse, Map as MapIcon, MapPin, Navigation, Plus, Route, Search, Share2, Trash2, Users, Wand2, Pencil, Sparkles, CheckCircle2, Hourglass, Building2 } from 'lucide-react'
import { ago, del, download, get, post, put } from '../api'
import { go, useLoad } from '../hooks'
import { useApp } from '../ctx'
import { Badge, Button, Card, Check, Chips, Confirm, Empty, ErrorBox, Input, LoadView, Loading, Modal, PageHead, Select, Switch, Tabs, Tags, Textarea, Progress } from '../components/ui'

import MapSlot from '../components/MapSlot'
const dur = (m) => { m = Math.round(m); const h = Math.floor(m / 60); return h ? `${h} h ${String(m % 60).padStart(2, '0')} min` : `${m} min` }
const S = '/services'

/* ---------- shared: place picker with live search ---------- */
function PlacePicker({ label, value, onChange, types }: { label?: string; value: { id: string; name: string } | null | undefined; onChange: (v: any) => void; types?: string[] }) {
  const [q, setQ] = useState(value?.name || ''), [res, setRes] = useState<any[]>([]), [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => { setQ(value?.name || '') }, [value?.id])
  useEffect(() => {
    if (!open) return
    const id = setTimeout(() => post(`${S}/travel/search`, { q, limit: 8, types }).then((r) => setRes(r.results)).catch(() => setRes([])), 200)
    return () => clearTimeout(id)
  }, [q, open])
  useEffect(() => { const f = (e) => !box.current?.contains(e.target) && setOpen(false); document.addEventListener('mousedown', f); return () => document.removeEventListener('mousedown', f) }, [])
  return (
    <div className="field" ref={box} style={{ position: 'relative' }}>
      {label && <label>{label}</label>}
      <div className="input-wrap"><span className="lead"><MapPin size={20} /></span>
        <input className="input has-lead" value={q} placeholder="Type a city or place…" onFocus={() => setOpen(true)} onChange={(e) => { setQ(e.target.value); setOpen(true); if (value) onChange(null) }} aria-label={label || 'Place'} autoComplete="off" /></div>
      {open && res.length > 0 && <div className="menu" style={{ left: 0, right: 0, top: '100%', marginTop: 6, maxHeight: 280, overflow: 'auto' }}>{res.map((r) => (
        <button type="button" key={r.id} onClick={() => { onChange({ id: r.id, name: r.name }); setQ(r.name); setOpen(false) }}><MapPin size={16} /><span><b>{r.name}</b><span className="xs muted" style={{ display: 'block' }}>{r.city_name}{r.category ? ` · ${r.category}` : ''}</span></span></button>))}</div>}
    </div>
  )
}

function Conditions({ c, set }) {
  return (
    <div className="row wrap" style={{ gap: 16 }}>
      <label className="field" style={{ minWidth: 150 }}><span className="label">Leaving at <b style={{ color: 'var(--text)' }}>{String(Math.floor(c.hour)).padStart(2, '0')}:{c.hour % 1 ? '30' : '00'}</b></span><input type="range" min="0" max="23.5" step="0.5" value={c.hour} onChange={(e) => set({ ...c, hour: +e.target.value })} style={{ accentColor: 'var(--cyan)' }} aria-label="Departure hour" /></label>
      <Check checked={c.rain} onChange={(e) => set({ ...c, rain: e.target.checked })}><CloudRain size={16} /> Rain</Check>
      <Check checked={c.weekend} onChange={(e) => set({ ...c, weekend: e.target.checked })}>Weekend</Check>
    </div>
  )
}

function RouteSketch({ geometry = [], waypoints = [] }: { geometry?: number[][]; waypoints?: { name: string; lat: number; lon: number }[] }) {
  if (geometry.length < 2) return null
  const xs = geometry.map((p) => p[0]), ys = geometry.map((p) => p[1])
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)], W = 520, H = 260, pad = 24
  const sx = (x) => pad + ((x - x0) / Math.max(x1 - x0, 1e-6)) * (W - 2 * pad), sy = (y) => H - pad - ((y - y0) / Math.max(y1 - y0, 1e-6)) * (H - 2 * pad)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Route sketch" style={{ width: '100%', background: 'var(--surface-2)', borderRadius: 18, border: '1px solid var(--border)' }}>
      <polyline fill="none" stroke="var(--cyan)" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" points={geometry.map((p) => `${sx(p[0])},${sy(p[1])}`).join(' ')} />
      {waypoints.map((w, i) => <g key={i}><circle cx={sx(w.lon)} cy={sy(w.lat)} r="7" fill={i === 0 ? 'var(--ok)' : 'var(--violet)'} stroke="#fff" strokeWidth="2" /><text x={sx(w.lon) + 10} y={sy(w.lat) - 8} fontSize="12" fill="var(--text)">{w.name}</text></g>)}
    </svg>
  )
}

function RouteMap({ geometry, waypoints, height = 380 }: { geometry?: number[][]; waypoints?: any[]; height?: number }) {
  if (!geometry?.length && !waypoints?.length) return null
  return <MapSlot geometry={geometry} waypoints={waypoints} height={height} fallback={<RouteSketch geometry={geometry} waypoints={waypoints} />} />
}

/* ---------- Travel planner ---------- */
export function Travel() {
  const { isGuest } = useApp()
  const [tab, setTab] = useState('journey')
  return (
    <>
      <PageHead title="Travel planner" sub="Plan journeys across Cameroon with traffic-aware time estimates (sample road data)." />
      <div style={{ marginBottom: 18 }}><Tabs value={tab} onChange={setTab} tabs={[['journey', 'Journey', Navigation], ['plan', 'Multi-stop', Route], ['departure', 'Best departure', Clock], ['nearby', 'Nearby', MapPin], ['discover', 'Discover', Compass], ['explore', 'Explore map', Globe]]} /></div>
      {tab === 'journey' && <Journey />}{tab === 'plan' && <MultiStop />}{tab === 'departure' && <Departure />}{tab === 'nearby' && <Nearby />}{tab === 'discover' && <Discover />}{tab === 'explore' && <Explore />}
    </>
  )
}

function useCall() {
  const [res, setRes] = useState<any>(null), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const run = async (fn: () => Promise<any>) => { setBusy(true); setErr(''); try { setRes(await fn()) } catch (e: any) { setErr(e.message); setRes(null) } finally { setBusy(false) } }
  return { res, err, busy, run }
}

function Journey() {
  const [a, setA] = useState({ id: 'city:yaounde', name: 'Yaoundé' }), [b, setB] = useState<any>(null), [c, setC] = useState({ hour: 8, rain: false, weekend: false }), [mode, setMode] = useState('time'); const q = useCall()
  return (
    <div className="split">
      <Card title="Where to?" icon={Navigation}><div className="stack">
        <PlacePicker label="From" value={a} onChange={setA} /><PlacePicker label="To" value={b} onChange={setB} /><Conditions c={c} set={setC} />
        <div className="field"><label>Optimise for</label><Chips options={[['time', 'Fastest'], ['distance', 'Shortest']]} value={mode} onChange={setMode} /></div>
        <ErrorBox>{q.err}</ErrorBox><Button icon={Navigation} loading={q.busy} disabled={!a || !b} onClick={() => q.run(() => post(`${S}/travel/journey`, { from: a.id, to: b.id, ...c, mode }))}>Find route</Button></div></Card>
      <Card title="Your route" icon={Route}>{!q.res ? <Empty icon={Navigation} title="Choose two places" /> : <Result r={q.res} />}</Card>
    </div>
  )
}
function Result({ r }: { r: any }) {
  return (
    <div className="stack">
      <RouteMap geometry={r.geometry} waypoints={r.waypoints} height={300} />
      <div className="grid c3" style={{ gap: 10 }}><div className="stat"><b style={{ fontSize: 22 }}>{dur(r.minutes)}</b><span>Travel time</span></div><div className="stat"><b style={{ fontSize: 22 }}>{r.km} km</b><span>Distance</span></div><div className="stat"><b style={{ fontSize: 22 }}>{r.arrival}</b><span>Arrival{r.arrival_day ? ` (+${r.arrival_day}d)` : ''}</span></div></div>
      {r.multiplier > 1.15 && r.segments.some((s: any) => s.kind === 'local') && <div className="notice warn small">City traffic at {r.time} slows the local streets by about {Math.round((r.multiplier - 1) * 100)}% (free-flow total: {dur(r.free_flow_minutes)}). Intercity roads are estimated at free-flow speed.</div>}
      <div className="stack-sm">{r.segments.map((s, i) => <div className="item" key={i}><span className="step-num">{i + 1}</span><div className="grow"><div className="bold">{s.from} → {s.to}</div><div className="xs muted">{s.kind === 'road' ? 'Inter-city road' : 'Local streets'}{s.via?.length ? ` · via ${s.via.join(', ')}` : ''}{s.estimated ? ' · estimated' : ''}</div></div><Badge>{s.km} km · {dur(s.minutes)}</Badge></div>)}</div>
    </div>
  )
}

function MultiStop() {
  const [start, setStart] = useState({ id: 'city:yaounde', name: 'Yaoundé' }), [stops, setStops] = useState([null, null]), [c, setC] = useState({ hour: 9, rain: false, weekend: false }), [round, setRound] = useState(false); const q = useCall()
  const ready = start && stops.filter(Boolean).length >= 1
  return (
    <div className="split">
      <Card title="Stops" icon={Route}><div className="stack">
        <PlacePicker label="Start" value={start} onChange={setStart} />
        {stops.map((s, i) => <div key={i} className="row" style={{ alignItems: 'flex-end' }}><div className="grow"><PlacePicker label={`Stop ${i + 1}`} value={s} onChange={(v) => setStops(stops.map((x, j) => (j === i ? v : x)))} /></div>{stops.length > 1 && <button className="icon-btn" aria-label="Remove stop" onClick={() => setStops(stops.filter((_, j) => j !== i))}><Trash2 size={16} /></button>}</div>)}
        <div><Button variant="soft" size="sm" icon={Plus} onClick={() => setStops([...stops, null])} disabled={stops.length >= 8}>Add stop</Button></div>
        <Conditions c={c} set={setC} /><Check checked={round} onChange={(e) => setRound(e.target.checked)}>Return to start</Check><ErrorBox>{q.err}</ErrorBox>
        <Button icon={Wand2} loading={q.busy} disabled={!ready} onClick={() => q.run(() => post(`${S}/travel/plan`, { start: start.id, stops: stops.filter(Boolean).map((s: any) => s.id), round_trip: round, ...c }))}>Optimise my order</Button></div></Card>
      <Card title="Best order" icon={Sparkles}>{!q.res ? <Empty icon={Route} title="Add 2+ places" >The planner finds the quickest visiting order.</Empty> : (
        <div className="stack"><RouteMap geometry={q.res.geometry} waypoints={q.res.waypoints} />
          <div className="row between"><b>{dur(q.res.total_minutes)} · {q.res.km} km</b>{q.res.saved_minutes > 0 && <Badge tone="ok">Saves {dur(q.res.saved_minutes)}</Badge>}</div>
          <div className="stack-sm">{q.res.legs.map((l, i) => <div className="item" key={i}><span className="step-num">{i + 1}</span><div className="grow bold">{l.from_name} → {l.to_name}</div><Badge>{dur(l.minutes)}</Badge></div>)}</div>
          <p className="xs faint">Ordered with a genetic algorithm compared against greedy and exact search.</p></div>)}</Card>
    </div>
  )
}

function Departure() {
  const [a, setA] = useState({ id: 'city:yaounde', name: 'Yaoundé' }), [b, setB] = useState<any>(null), [c, setC] = useState({ rain: false, weekend: false }); const q = useCall()
  const max = q.res ? Math.max(...q.res.profile.map((p) => p.minutes)) : 1
  return (
    <div className="split">
      <Card title="Find the best time to leave" icon={Clock}><div className="stack"><PlacePicker label="From" value={a} onChange={setA} /><PlacePicker label="To" value={b} onChange={setB} />
        <div className="row wrap"><Check checked={c.rain} onChange={(e) => setC({ ...c, rain: e.target.checked })}>Rain</Check><Check checked={c.weekend} onChange={(e) => setC({ ...c, weekend: e.target.checked })}>Weekend</Check></div><ErrorBox>{q.err}</ErrorBox>
        <Button icon={Clock} loading={q.busy} disabled={!a || !b} onClick={() => q.run(() => post(`${S}/travel/departure`, { from: a.id, to: b.id, ...c }))}>Scan the day</Button></div></Card>
      <Card title="Travel time by departure hour" icon={Clock}>{!q.res ? <Empty icon={Clock} title="Pick a journey" /> : (
        <div className="stack"><div className="notice"><b>Leave around {q.res.best_time}</b> — {dur(q.res.best_minutes)}, arriving {q.res.arrival}. {q.res.all_in_daylight ? 'Whole trip in daylight.' : 'Part of this trip is after dark.'}</div>
          <div className="bars">{q.res.profile.map((p) => <div className="bar-row" key={p.hour}><span className="muted">{String(Math.floor(p.hour)).padStart(2, '0')}:{p.hour % 1 ? '30' : '00'}{p.night ? ' 🌙' : ''}</span><div className="progress"><i style={{ width: `${(p.minutes / max) * 100}%` }} /></div><b className="xs">{Math.round(p.minutes)}</b></div>)}</div><p className="xs faint">Minutes of travel per departure time.</p></div>)}</Card>
    </div>
  )
}

function Nearby() {
  const [a, setA] = useState({ id: 'city:yaounde', name: 'Yaoundé' }), [type, setType] = useState('health'), [c, setC] = useState({ hour: 9, rain: false, weekend: false }); const q = useCall()
  return (
    <div className="split">
      <Card title="What's the closest…" icon={MapPin}><div className="stack"><PlacePicker label="I'm at" value={a} onChange={setA} /><div className="field"><label>Looking for</label><Chips options={[['health', 'Hospital / clinic'], ['pharmacy', 'Pharmacy'], ['bank', 'Bank / ATM'], ['restaurant', 'Restaurant']]} value={type} onChange={setType} /></div><Conditions c={c} set={setC} /><ErrorBox>{q.err}</ErrorBox>
        <Button icon={MapPin} loading={q.busy} disabled={!a} onClick={() => q.run(() => post(`${S}/travel/nearest`, { from: a.id, types: [type], ...c }))}>Find nearest</Button></div></Card>
      <Card title="Nearest" icon={Navigation}>{!q.res ? <Empty icon={MapPin} title="Choose a starting point" /> : <div className="stack"><div className="row"><div className="logo-sq"><MapPin size={20} /></div><div className="grow"><h4>{q.res.to.name}</h4><div className="small muted">{q.res.to.city_name}</div></div></div><Result r={q.res} /></div>}</Card>
    </div>
  )
}

function Discover() {
  const meta = useLoad(() => get(`${S}/travel/meta`), []), [sel, setSel] = useState<any[]>([]), [city, setCity] = useState('yaounde'); const q = useCall()
  const [text, setText] = useState('')
  return (
    <div className="split">
      <Card title="What do you enjoy?" icon={Compass}><div className="stack"><Select label="City" value={city} onChange={(e) => setCity(e.target.value)} options={(meta.data?.cities || []).map((c) => ({ value: c.id, label: c.name }))} />
        <div className="field"><label>Interests</label><div className="chips">{(meta.data?.interests || []).map((i) => <button key={i} className={`chip ${sel.includes(i) ? 'on' : ''}`} onClick={() => setSel(sel.includes(i) ? sel.filter((x) => x !== i) : [...sel, i])}>{i}</button>)}</div></div>
        <Button icon={Sparkles} loading={q.busy} disabled={!sel.length} onClick={() => q.run(() => post(`${S}/travel/recommend`, { interests: sel, city, limit: 8 }))}>Recommend places</Button><ErrorBox>{q.err}</ErrorBox></div></Card>
      <Card title="Suggestions" icon={Sparkles}>{!q.res ? <Empty icon={Compass} title="Pick a few interests" /> : <div className="stack-sm">{q.res.results.map((p) => <div className="item" key={p.id}><div className="logo-sq"><MapPin size={18} /></div><div className="grow"><div className="bold">{p.name}</div><div className="xs muted">{p.city_name}{p.quartier ? ` · ${p.quartier}` : ''} · {p.category}</div></div>{p.score != null && <Badge tone="cyan">{Math.round(p.score * 100)}%</Badge>}</div>)}</div>}</Card>
    </div>
  )
}

function Explore() {
  const meta = useLoad(() => get(`${S}/travel/meta`), [])
  const [picked, setPicked] = useState<any>(null)
  const markers = useMemo(() => (meta.data?.cities || []).map((c: any) => ({ id: c.id, name: c.name, lat: c.lat, lon: c.lon, label: c.places > 0 ? String(c.places) : '', sub: `${c.region} · ${c.places} places` })), [meta.data])
  return (
    <div className="stack">
      {!meta.data ? <Loading /> : <MapSlot markers={markers} height={520} onMarkerClick={(m) => setPicked(meta.data.cities.find((c: any) => c.id === m.id))} />}
      {picked && <Card title={picked.name} icon={MapPin} action={<Button size="sm" variant="soft" onClick={() => setPicked(null)}>Close</Button>}><div className="row wrap"><Badge tone="cyan">{picked.region}</Badge><Badge>{picked.places} places</Badge><Badge>{picked.kind}</Badge></div></Card>}
      <p className="xs faint">Tap a city for details. Use Globe for the spinning-earth view, 3D for extruded buildings, Satellite for imagery and Relief for terrain. Map data © OpenStreetMap contributors.</p>
    </div>
  )
}

/* ---------- My trips ---------- */
export function Trips() {
  const { toast } = useApp()
  const state = useLoad(() => get(`${S}/trips`), [])
  const [edit, setEdit] = useState<any>(null), [view, setView] = useState<any>(null), [confirm, setConfirm] = useState<any>(null), [shared, setShared] = useState<any>(null), [code, setCode] = useState('')
  const openShared = async () => { try { setShared(await get(`${S}/trips/shared/${encodeURIComponent(code.trim())}`)); setCode('') } catch (e: any) { toast(e.message, 'bad') } }
  const open = async (id) => { try { setView(await get(`${S}/trips/${id}`)) } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="My trips" sub="Save itineraries, optimise your days and share them."><Button icon={Plus} onClick={() => setEdit({ title: '', description: '', start_date: '', end_date: '', stops: [] })}>New trip</Button></PageHead>
      <div className="row wrap" style={{ marginBottom: 16 }}><input className="input sm" style={{ maxWidth: 320 }} placeholder="Open a shared trip (paste its code)" value={code} onChange={(e) => setCode(e.target.value)} aria-label="Shared trip code" /><Button size="sm" variant="soft" disabled={code.trim().length < 8} onClick={openShared}>Open shared trip</Button></div>
      <LoadView state={state.data ? { ...state, data: state.data.trips } : state} empty={<Empty icon={MapIcon} title="No trips yet">Plan one and keep it here.</Empty>}>
        {(items) => <div className="grid auto">{items.map((t) => (
          <Card key={t.id}><div className="stack-sm"><div className="row between"><h4>{t.title}</h4>{t.shared && <Badge tone="cyan" icon={Share2}>Shared</Badge>}</div><p className="small muted">{t.description}</p>
            <div className="small muted">{t.start_date || 'No dates'}{t.end_date && ` → ${t.end_date}`} · {t.stops} stops · {t.days} day(s)</div><Tags items={t.cities} limit={5} />
            <div className="row wrap"><Button size="sm" onClick={() => open(t.id)}>Open</Button><Button size="sm" variant="soft" icon={Pencil} onClick={async () => setEdit(await get(`${S}/trips/${t.id}`))}>Edit</Button><Button size="sm" variant="danger" icon={Trash2} aria-label="Delete trip" onClick={() => setConfirm(t)} /></div></div></Card>))}</div>}
      </LoadView>
      {edit && <TripForm trip={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); state.reload(true); toast('Trip saved', 'ok') }} />}
      {shared && <TripView readonly trip={shared} onClose={() => setShared(null)} />}
      {view && <TripView trip={view} onClose={() => { setView(null); state.reload(true) }} />}
      {confirm && <Confirm danger title="Delete trip?" text={`“${confirm.title}” will be removed.`} yes="Delete" onNo={() => setConfirm(null)} onYes={async () => { await del(`${S}/trips/${confirm.id}`).catch((e) => toast(e.message, 'bad')); setConfirm(null); state.reload(true) }} />}
    </>
  )
}
function TripForm({ trip, onClose, onSaved }) {
  const [f, setF] = useState({ ...trip, stops: (trip.stops || []).map((s) => ({ place: { id: s.place, name: s.name }, day: s.day, notes: s.notes || '' })) }), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const save = async () => {
    setBusy(true); setErr('')
    const body = { title: f.title, description: f.description, start_date: f.start_date || null, end_date: f.end_date || null, stops: f.stops.filter((s) => s.place).map((s) => ({ place: s.place.id, day: s.day, notes: s.notes })) }
    try { trip.id ? await put(`${S}/trips/${trip.id}`, body) : await post(`${S}/trips`, body); onSaved() } catch (e: any) { setErr(e.message); setBusy(false) }
  }
  const upd = (i, p) => setF({ ...f, stops: f.stops.map((s, j) => (j === i ? { ...s, ...p } : s)) })
  return (
    <Modal wide title={trip.id ? 'Edit trip' : 'New trip'} onClose={onClose} footer={<><Button variant="soft" onClick={onClose}>Cancel</Button><Button loading={busy} onClick={save}>Save trip</Button></>}>
      <div className="stack"><ErrorBox>{err}</ErrorBox>
        <div className="form-grid"><Input label="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /><div className="grid c2" style={{ gap: 8 }}><Input label="Start date" type="date" value={f.start_date || ''} onChange={(e) => setF({ ...f, start_date: e.target.value })} /><Input label="End date" type="date" value={f.end_date || ''} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></div><Textarea className="full" label="Notes" rows={2} value={f.description || ''} onChange={(e) => setF({ ...f, description: e.target.value })} /></div>
        <h4>Stops</h4>
        {f.stops.map((s, i) => <div key={i} className="editor-block"><div className="row" style={{ alignItems: 'flex-end' }}><div className="grow"><PlacePicker label={`Stop ${i + 1}`} value={s.place} onChange={(p) => upd(i, { place: p })} /></div><div style={{ width: 90 }}><Input label="Day" type="number" min="1" max="30" value={s.day} onChange={(e) => upd(i, { day: +e.target.value })} /></div><button className="icon-btn" aria-label="Remove stop" onClick={() => setF({ ...f, stops: f.stops.filter((_, j) => j !== i) })}><Trash2 size={16} /></button></div><Input placeholder="Note (optional)" value={s.notes} onChange={(e) => upd(i, { notes: e.target.value })} aria-label="Note" /></div>)}
        <div><Button variant="soft" size="sm" icon={Plus} onClick={() => setF({ ...f, stops: [...f.stops, { place: null, day: f.stops.at(-1)?.day || 1, notes: '' }] })}>Add stop</Button></div></div>
    </Modal>
  )
}
function TripView({ trip: t0, onClose, readonly = false }: { trip: any; onClose: () => void; readonly?: boolean }) {
  const { toast } = useApp()
  const [t, setT] = useState(t0), [busy, setBusy] = useState('')
  const optimise = async () => { setBusy('o'); try { const r = await post(`${S}/trips/${t.id}/optimize`, {}); setT(r); toast(r.saved_minutes > 0 ? `Saved ${dur(r.saved_minutes)} by reordering` : 'Already in the best order', 'ok') } catch (e: any) { toast(e.message, 'bad') } finally { setBusy('') } }
  const share = async (enable) => { try { const r = await post(`${S}/trips/${t.id}/share`, { enable }); setT({ ...t, shared: enable, share_token: r.share_token }) } catch (e: any) { toast(e.message, 'bad') } }
  return (
    <Modal wide title={t.title} onClose={onClose}>
      <div className="stack">
        {t.route && <><div className="grid c3" style={{ gap: 10 }}><div className="stat"><b style={{ fontSize: 22 }}>{t.route.stops}</b><span>Stops</span></div><div className="stat"><b style={{ fontSize: 22 }}>{t.route.km} km</b><span>Total distance</span></div><div className="stat"><b style={{ fontSize: 22 }}>{dur(t.route.minutes)}</b><span>Driving time</span></div></div><RouteMap geometry={t.route.geometry} waypoints={t.route.waypoints} height={340} />
          {t.route.warnings?.map((w) => <div className="notice warn small" key={w}><AlertTriangle size={14} style={{ verticalAlign: -2 }} /> {w}</div>)}
          {t.route.days.map((d) => <div key={d.day}><h4 style={{ margin: '4px 0 8px' }}>Day {d.day} <span className="muted small">· {d.km} km · {dur(d.minutes)}</span></h4><div className="stack-sm">{d.stops.map((s, i) => <div className="item" key={i}><span className="step-num">{i + 1}</span><div className="grow"><div className="bold">{s.name}</div><div className="xs muted">{s.city_name}{s.notes ? ` · ${s.notes}` : ''}</div></div></div>)}</div></div>)}</>}
        {!readonly && <div className="row wrap"><Button variant="soft" icon={Wand2} loading={busy === 'o'} onClick={optimise}>Optimise order</Button>{t.shared ? <Button variant="soft" onClick={() => share(false)}>Stop sharing</Button> : <Button variant="soft" icon={Share2} onClick={() => share(true)}>Share</Button>}</div>}
        {!readonly && t.shared && t.share_token && <div className="notice small">Share code: <b style={{ wordBreak: 'break-all', userSelect: 'all' }}>{t.share_token}</b><br />Anyone signed in can open it from <i>My trips → Open shared trip</i>.</div>}
      </div>
    </Modal>
  )
}

/* ---------- Health guidance ---------- */
const LEVEL = { self_care: ['ok', CheckCircle2], clinic: ['warn', HeartPulse], emergency: ['bad', AlertTriangle] }
export function Health() {
  const meta = useLoad(() => get(`${S}/health-guidance/meta`), [])
  const [sym, setSym] = useState<any[]>([]), [age, setAge] = useState('adult'), [days, setDays] = useState(2), [loc, setLoc] = useState(''), [hour, setHour] = useState(9); const q = useCall()
  const m = meta.data
  return (
    <>
      <PageHead title="Health guidance" sub="Educational symptom guidance — it never replaces a health professional." />
      <div className="notice warn" style={{ marginBottom: 18 }}><AlertTriangle size={16} style={{ verticalAlign: -3 }} /> {m?.disclaimer || 'Educational demo.'} <b>If you think it is an emergency, call your local emergency number or go to the nearest hospital now.</b></div>
      {!m ? <Loading /> : (
        <div className="split">
          <Card title="Your symptoms" icon={HeartPulse}><div className="stack">
            <div className="field"><label>Select all that apply</label><div className="chips">{m.symptoms.map((s) => <button key={s.id} className={`chip ${sym.includes(s.id) ? 'on' : ''}`} onClick={() => setSym(sym.includes(s.id) ? sym.filter((x) => x !== s.id) : [...sym, s.id])}>{s.label}</button>)}</div></div>
            <div className="field"><label>Warning signs</label><div className="chips">{m.red_flags.map((s) => <button key={s.id} className={`chip ${sym.includes(s.id) ? 'on' : ''}`} style={sym.includes(s.id) ? { borderColor: 'var(--bad)', color: 'var(--bad)' } : undefined} onClick={() => setSym(sym.includes(s.id) ? sym.filter((x) => x !== s.id) : [...sym, s.id])}>{s.label}</button>)}</div></div>
            <div className="grid c2"><Select label="Age group" value={age} onChange={(e) => setAge(e.target.value)} options={m.ages} /><Input label="Days with symptoms" type="number" min="0" max="60" value={days} onChange={(e) => setDays(+e.target.value)} /></div>
            <Select label="Where are you? (to find the nearest facility)" value={loc} onChange={(e) => setLoc(e.target.value)} options={[{ value: '', label: 'Not specified' }, ...m.locations.map((l) => ({ value: l.id, label: l.name }))]} />
            <ErrorBox>{q.err}</ErrorBox><Button icon={HeartPulse} loading={q.busy} disabled={!sym.length} onClick={() => q.run(() => post(`${S}/health-guidance/triage`, { symptoms: sym, age, days, location: loc || null, hour }))}>Get guidance</Button></div></Card>
          <Card title="Guidance" icon={CheckCircle2}>{!q.res ? <Empty icon={HeartPulse} title="Select your symptoms" /> : (() => { const [tone, Icon] = LEVEL[q.res.level] || ['', HeartPulse]; return (
            <div className="stack"><div className={`notice ${tone === 'bad' ? '' : ''}`} style={{ borderColor: `var(--${tone === 'ok' ? 'ok' : tone === 'warn' ? 'warn' : 'bad'})` }}><div className="row"><Icon size={26} /><div><b style={{ fontSize: 18 }}>{q.res.level_label}</b><div className="small">{q.res.advice}</div></div></div></div>
              {q.res.red_flags?.length > 0 && <div className="error">Warning signs selected: {q.res.red_flags.join(', ')}. Seek urgent care.</div>}
              <p className="small muted">{q.res.reason}</p>
              <div className="bars">{(Object.entries(q.res.probabilities) as [string, number][]).map(([k, v]) => <div className="bar-row" key={k}><span className="muted">{k.replace('_', ' ')}</span><Progress value={Math.round(v * 100)} /><b className="xs">{Math.round(v * 100)}%</b></div>)}</div>
              {q.res.facility && <div className="item"><div className="logo-sq"><Building2 size={20} /></div><div className="grow"><div className="bold">{q.res.facility.name || q.res.facility.to?.name}</div><div className="xs muted">Nearest facility{q.res.facility.minutes != null ? ` · about ${dur(q.res.facility.minutes)} away` : ''}</div></div></div>}
              <p className="xs faint">{q.res.disclaimer}</p></div>) })()}</Card>
        </div>)}
    </>
  )
}

/* ---------- Service queues ---------- */
export function Queues() {
  const meta = useLoad(() => get(`${S}/queues/meta`), [])
  const m = meta.data
  const [service, setService] = useState(''), [cell, setCell] = useState([6, 12]), [prio, setPrio] = useState(1); const rec = useCall(), sch = useCall(), tune = useCall()
  useEffect(() => { if (m && !service) setService(m.services[0]) }, [m])
  return (
    <>
      <PageHead title="Service queues" sub="A smart-counter simulator: pick the best counter, and schedule tickets to cut waiting time." />
      {!m ? <Loading /> : (
        <div className="stack">
          <div className="grid c2">
            <Card title="Which counter should I join?" icon={Hourglass}><div className="stack">
              <Select label="Service" value={service} onChange={(e) => setService(e.target.value)} options={m.services} />
              <div className="grid c2"><Input label="My row (0–11)" type="number" min="0" max={m.rows - 1} value={cell[0]} onChange={(e) => setCell([+e.target.value, cell[1]])} /><Input label="My column (0–23)" type="number" min="0" max={m.cols - 1} value={cell[1]} onChange={(e) => setCell([cell[0], +e.target.value])} /></div>
              <div className="field"><label>Priority</label><Chips options={[[1, 'Normal'], [2, 'Priority'], [3, 'Urgent']]} value={prio} onChange={setPrio} /></div><ErrorBox>{rec.err}</ErrorBox>
              <Button icon={Users} loading={rec.busy} onClick={() => rec.run(() => post(`${S}/queues/recommend`, { service, cell, priority: prio, hour: 9 }))}>Recommend a counter</Button>
              {rec.res && <div className="stack-sm"><div className="notice"><b>Go to counter {rec.res.best.counter}</b> — about {Math.round(rec.res.best.total_minutes)} min in total ({Math.round(rec.res.best.walk_minutes * 10) / 10} min walking + {Math.round(rec.res.best.wait_minutes)} min waiting, {rec.res.best.queue_length} people ahead).</div>
                {rec.res.options.map((o) => <div className="item" key={o.counter}><b>{o.counter}</b><div className="grow xs muted">{o.queue_length} in queue · walk {Math.round(o.walk_minutes * 10) / 10} min · wait {Math.round(o.wait_minutes)} min</div><Badge tone={o.counter === rec.res.best.counter ? 'ok' : ''}>{Math.round(o.total_minutes)} min</Badge></div>)}</div>}
            </div></Card>
            <Card title="Schedule a batch of tickets" icon={Wand2}><div className="stack"><p className="small muted">A genetic algorithm assigns demo tickets to counters and is compared with first-come-first-served.</p><ErrorBox>{sch.err}</ErrorBox>
              <Button icon={Wand2} loading={sch.busy} onClick={() => sch.run(() => post(`${S}/queues/schedule`, { n: 10 }))}>Schedule 10 demo tickets</Button>
              {sch.res && <div className="stack-sm"><div className="notice">Average weighted wait: <b>{sch.res.weighted_wait_ga}</b> min vs <b>{sch.res.weighted_wait_fifo}</b> first-come-first-served — <b>{sch.res.improvement_vs_fifo_pct}%</b> better.</div>
                <div className="table-wrap"><table className="table"><thead><tr><th>Ticket</th><th>Service</th><th>Counter</th><th>Wait</th></tr></thead><tbody>{sch.res.plan.map((p) => <tr key={p.ticket}><td>{p.ticket}</td><td>{p.service}</td><td>{p.counter}</td><td>{Math.round(p.wait)} min</td></tr>)}</tbody></table></div></div>}
            </div></Card>
          </div>
          <Card title="Tune the dispatcher" icon={Sparkles} action={<Button size="sm" variant="soft" loading={tune.busy} onClick={() => tune.run(() => post(`${S}/queues/tune`))}>Run particle-swarm tuning</Button>}>
            {!tune.res ? <p className="muted small">Tunes the dispatcher's weights with particle-swarm optimisation to reduce total weighted waiting.</p> : <div className="notice">Objective improved from <b>{tune.res.objective_fifo}</b> (FIFO) to <b>{tune.res.objective_tuned}</b> with weights wait {tune.res.params.wait_weight}, priority {tune.res.params.priority_weight}, duration {tune.res.params.duration_weight}.</div>}
          </Card>
        </div>)}
    </>
  )
}

/* ---------- Placements (recruiter / admin) ---------- */
export function Placements() {
  const { toast } = useApp()
  const state = useLoad(() => get(`${S}/placements`), [])
  const [open, setOpen] = useState(false), [confirm, setConfirm] = useState<any>(null)
  const d = state.data
  return (
    <>
      <PageHead title="Placements" sub="Record where people were placed and compare pay with the minimum wage."><Button variant="soft" icon={Download} onClick={() => download(`${S}/placements/export`, {}, 'placements.csv').catch((e) => toast(e.message, 'bad'))}>Export CSV</Button><Button icon={Plus} onClick={() => setOpen(true)}>Add placement</Button></PageHead>
      <LoadView state={state}>{() => (
        <div className="stack">
          <div className="grid c3"><div className="stat"><b>{d.summary.total}</b><span>Records</span></div><div className="stat"><b>{d.summary.people}</b><span>People placed</span></div><div className="stat"><b>{d.summary.above_floor}/{d.summary.total}</b><span>At or above minimum wage ({new Intl.NumberFormat('fr-FR').format(d.wage_floor)} XAF)</span></div></div>
          <Card className="pad-sm">{d.records.length === 0 ? <Empty icon={Users} title="No placements yet" /> : <div className="table-wrap"><table className="table"><thead><tr><th>Role</th><th>Team</th><th>Place</th><th>Start</th><th>People</th><th>Monthly pay</th><th /></tr></thead><tbody>{d.records.map((p) => <tr key={p.id}><td><b>{p.jobTitle}</b>{p.demo && <div><Badge>sample</Badge></div>}</td><td className="small">{p.team}</td><td>{p.place}</td><td className="small">{p.startDate}</td><td>{p.people}</td><td><Badge tone={p.monthlyPay >= d.wage_floor ? 'ok' : 'warn'}>{new Intl.NumberFormat('fr-FR').format(p.monthlyPay)} XAF</Badge></td><td style={{ textAlign: 'right' }}>{!p.demo && <Button size="sm" variant="danger" icon={Trash2} aria-label="Delete placement" onClick={() => setConfirm(p)} />}</td></tr>)}</tbody></table></div>}</Card>
        </div>)}</LoadView>
      {open && <PlacementForm onClose={() => setOpen(false)} onSaved={() => { setOpen(false); state.reload(true); toast('Placement recorded', 'ok') }} />}
      {confirm && <Confirm danger title="Delete record?" text={`“${confirm.jobTitle}” will be removed.`} yes="Delete" onNo={() => setConfirm(null)} onYes={async () => { await del(`${S}/placements/${confirm.id}`).catch((e) => toast(e.message, 'bad')); setConfirm(null); state.reload(true) }} />}
    </>
  )
}
function PlacementForm({ onClose, onSaved }) {
  const today = new Date().toISOString().slice(0, 10)
  const [f, setF] = useState({ jobTitle: '', team: '', place: '', startDate: today, people: 1, monthlyPay: '', consent: false, consentName: '', consentDate: today }), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const save = async () => { setBusy(true); setErr(''); try { await post(`${S}/placements`, { ...f, people: +f.people, monthlyPay: +f.monthlyPay || 0 }); onSaved() } catch (e: any) { setErr(e.message); setBusy(false) } }
  return (
    <Modal title="Add placement" onClose={onClose} footer={<><Button variant="soft" onClick={onClose}>Cancel</Button><Button loading={busy} onClick={save}>Save</Button></>}>
      <div className="stack"><ErrorBox>{err}</ErrorBox><div className="form-grid"><Input label="Job title" value={f.jobTitle} onChange={set('jobTitle')} /><Input label="Team / employer" value={f.team} onChange={set('team')} /><Input label="Place" value={f.place} onChange={set('place')} /><Input label="Start date" type="date" value={f.startDate} onChange={set('startDate')} />
        <Input label="People placed" type="number" min="1" value={f.people} onChange={set('people')} /><Input label="Monthly pay (XAF)" type="number" min="0" value={f.monthlyPay} onChange={set('monthlyPay')} /></div>
        <div className="editor-block"><Check checked={f.consent} onChange={set('consent')}>The people placed (or their guardians) agreed to have this recorded.</Check><div className="form-grid"><Input label="Consent given by" value={f.consentName} onChange={set('consentName')} /><Input label="Consent date" type="date" value={f.consentDate} onChange={set('consentDate')} /></div></div></div>
    </Modal>
  )
}
