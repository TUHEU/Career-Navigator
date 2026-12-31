import React, { useEffect, useMemo, useRef, useState } from 'react'
import maplibregl from 'maplibre-gl'
import type { Map as MLMap, Marker, StyleSpecification } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { Box, Globe, Map as MapIcon, Mountain, Satellite, TriangleAlert } from 'lucide-react'

// Maps commonly request a few dozen raster tiles on first paint. Raising the
// default concurrency helps mobile connections fill the visible area sooner.
maplibregl.setMaxParallelImageRequests(24)
maplibregl.prewarm()

export interface MapPoint { name: string; lat: number; lon: number; kind?: string; num?: number }
export interface MapMarker { id: string; name: string; lat: number; lon: number; label?: string; sub?: string }
type Mode = 'streets' | '3d' | 'satellite'

const raster = (tiles: string[], attribution: string, maxzoom = 19): StyleSpecification => ({
  version: 8,
  sources: { base: { type: 'raster', tiles, tileSize: 256, attribution, maxzoom } },
  layers: [{ id: 'base', type: 'raster', source: 'base' }],
})
// OpenStreetMap streets · OpenFreeMap vector style with extruded 3-D buildings · Esri satellite imagery. All free, no API key.
const STYLES: Record<Mode, StyleSpecification | string> = {
  streets: raster(['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'),
  '3d': 'https://tiles.openfreemap.org/styles/liberty',
  satellite: raster(['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'], 'Imagery © Esri, Maxar, Earthstar Geographics', 18),
}
const DEM = { type: 'raster-dem' as const, tiles: ['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'], encoding: 'terrarium' as const, tileSize: 256, maxzoom: 14 }
const CAMEROON: [number, number] = [12.5, 5.9]

interface Props {
  geometry?: number[][]            // [[lon, lat], …] route polyline
  waypoints?: MapPoint[]           // numbered stops
  markers?: MapMarker[]            // free markers (e.g. jobs per city)
  onMarkerClick?: (m: MapMarker) => void
  height?: number
  initialMode?: Mode
  initialGlobe?: boolean
  fallback?: React.ReactNode
}

export default function MapView({ geometry, waypoints, markers, onMarkerClick, height = 420, initialMode = 'streets', initialGlobe = false, fallback }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<MLMap | null>(null)
  const pins = useRef<Marker[]>([])
  const [mode, setMode] = useState<Mode>(initialMode)
  const [globe, setGlobe] = useState(initialGlobe)
  const [relief, setRelief] = useState(false)
  const [failed, setFailed] = useState(false)
  const [tileTrouble, setTileTrouble] = useState(false)
  const ready = useRef(false)
  const live = useRef({ mode, globe, relief, geometry, waypoints, markers, onMarkerClick })
  live.current = { mode, globe, relief, geometry, waypoints, markers, onMarkerClick }
  const reduced = useMemo(() => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches, [])

  // --- everything that must be re-applied after a style (re)load ---
  const applyExtras = () => {
    const m = map.current; if (!m || !ready.current) return
    try {
    const { mode, globe, relief, geometry } = live.current
    try { m.setProjection({ type: globe ? 'globe' : 'mercator' }) } catch { /* older engine */ }
    try {
      if (globe) m.setSky({ 'sky-color': '#071433', 'horizon-color': '#1d4ed8', 'fog-color': '#0b1226', 'sky-horizon-blend': 0.6, 'horizon-fog-blend': 0.6, 'fog-ground-blend': 0.4, 'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 1, 5, 1, 7, 0] } as never)
    } catch { /* sky is optional */ }
    try {
      if (relief) { if (!m.getSource('dem')) m.addSource('dem', DEM); m.setTerrain({ source: 'dem', exaggeration: 1.6 }) } else if (m.getTerrain()) m.setTerrain(null)
    } catch { /* terrain is optional */ }
    if (geometry && geometry.length > 1) {
      const data = { type: 'Feature' as const, properties: {}, geometry: { type: 'LineString' as const, coordinates: geometry } }
      const src = m.getSource('route') as maplibregl.GeoJSONSource | undefined
      if (src) src.setData(data)
      else {
        m.addSource('route', { type: 'geojson', data })
        m.addLayer({ id: 'route-casing', type: 'line', source: 'route', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': 9, 'line-opacity': 0.9 } })
        m.addLayer({ id: 'route-line', type: 'line', source: 'route', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#06b6d4', 'line-width': 5 } })
      }
    }
    void mode
    } catch (e) { console.warn('map extras skipped', e) }
  }

  // --- create the map once ---
  useEffect(() => {
    if (!box.current) return
    let m: MLMap
    try {
      m = new maplibregl.Map({ container: box.current, style: STYLES[live.current.mode], center: CAMEROON, zoom: live.current.globe ? 1.6 : 5.2, pitch: live.current.mode === '3d' ? 55 : 0, attributionControl: { compact: true }, fadeDuration: 0, refreshExpiredTiles: false, maxTileCacheZoomLevels: 3, canvasContextAttributes: { antialias: false } as never })
    } catch { setFailed(true); return }
    map.current = m
    m.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'top-right')
    m.addControl(new maplibregl.FullscreenControl(), 'top-right')
    m.addControl(new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: true }, trackUserLocation: false }), 'top-right')
    m.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left')
    let errors = 0
    m.on('style.load', () => { ready.current = true; errors = 0; setTileTrouble(false); applyExtras(); drawPins() })
    m.on('error', () => { errors += 1; if (errors > 4) setTileTrouble(true) })
    m.on('idle', () => { errors = 0; setTileTrouble(false) })
    const ro = new ResizeObserver(() => m.resize()); ro.observe(box.current)
    return () => { ro.disconnect(); pins.current.forEach((p) => p.remove()); m.remove(); map.current = null }
  }, []) // eslint-disable-line

  // --- markers + route + camera ---
  const drawPins = () => {
    const m = map.current; if (!m || !ready.current) return
    pins.current.forEach((p) => p.remove()); pins.current = []
    const { waypoints, markers, geometry, onMarkerClick } = live.current
    const bounds = new maplibregl.LngLatBounds()
    waypoints?.forEach((w, i) => {
      const el = document.createElement('div'); el.className = `map-pin ${w.kind === 'start' ? 'start' : ''}`; el.textContent = w.kind === 'start' ? '●' : String(w.num ?? i)
      pins.current.push(new maplibregl.Marker({ element: el }).setLngLat([w.lon, w.lat]).setPopup(new maplibregl.Popup({ offset: 18, closeButton: false }).setText(w.name)).addTo(m)); bounds.extend([w.lon, w.lat])
    })
    markers?.forEach((k) => {
      const el = document.createElement('button'); el.type = 'button'; el.className = 'map-dot'; el.textContent = k.label ?? ''; el.setAttribute('aria-label', k.name)
      el.addEventListener('click', (e) => { e.stopPropagation(); onMarkerClick?.(k) })
      const pop = new maplibregl.Popup({ offset: 16, closeButton: false }).setHTML(`<b>${k.name.replace(/</g, '&lt;')}</b>${k.sub ? `<div style="opacity:.75;font-size:12px">${k.sub.replace(/</g, '&lt;')}</div>` : ''}`)
      pins.current.push(new maplibregl.Marker({ element: el }).setLngLat([k.lon, k.lat]).setPopup(pop).addTo(m)); bounds.extend([k.lon, k.lat])
    })
    geometry?.forEach((p) => bounds.extend(p as [number, number]))
    if (!bounds.isEmpty()) {
      const opts = { padding: 40, maxZoom: 13, duration: 0, pitch: live.current.mode === '3d' ? 55 : 0 }
      if (live.current.globe && geometry && geometry.length > 1) m.fitBounds(bounds, { ...opts, maxZoom: 6 }); else m.fitBounds(bounds, opts)
    }
  }
  useEffect(() => {
    const m = map.current; if (!m) return
    const go = () => { applyExtras(); drawPins() }
    if (ready.current) { go(); if (!geometry?.length && m.getLayer('route-line')) { try { m.removeLayer('route-line'); m.removeLayer('route-casing'); m.removeSource('route') } catch { /* ignore */ } } }
  }, [geometry, waypoints, markers]) // eslint-disable-line

  useEffect(() => { if (!map.current) return; ready.current = false; map.current.setStyle(STYLES[mode]); map.current.easeTo({ pitch: mode === '3d' ? 55 : 0, duration: reduced ? 0 : 900 }) }, [mode]) // eslint-disable-line
  useEffect(() => { const m = map.current; if (!m) return; applyExtras(); if (globe) m.easeTo({ zoom: Math.min(m.getZoom(), 4), duration: reduced ? 0 : 1000 }) }, [globe, relief]) // eslint-disable-line

  if (failed) return <div className="map-fallback">{fallback ?? <><TriangleAlert size={22} /><span>The interactive map needs WebGL, which is not available on this device or browser.</span></>}</div>
  const Seg = ({ id, icon: I, label }: { id: Mode; icon: typeof MapIcon; label: string }) => <button type="button" className={`map-seg ${mode === id ? 'on' : ''}`} onClick={() => setMode(id)} aria-pressed={mode === id}><I size={15} />{label}</button>
  return (
    <div className="map-shell" style={{ height }}>
      <div ref={box} className={`map-canvas ${globe ? 'is-globe' : ''}`} role="application" aria-label="Interactive map" />
      <div className="map-tools">
        <div className="map-segs"><Seg id="streets" icon={MapIcon} label="Streets" /><Seg id="3d" icon={Box} label="3D" /><Seg id="satellite" icon={Satellite} label="Satellite" /></div>
        <div className="map-segs">
          <button type="button" className={`map-seg ${globe ? 'on' : ''}`} onClick={() => setGlobe(!globe)} aria-pressed={globe}><Globe size={15} />Globe</button>
          <button type="button" className={`map-seg ${relief ? 'on' : ''}`} onClick={() => setRelief(!relief)} aria-pressed={relief}><Mountain size={15} />Relief</button>
        </div>
      </div>
      {tileTrouble && <div className="map-note"><TriangleAlert size={15} /> Some map tiles can't load — check your connection.</div>}
    </div>
  )
}
