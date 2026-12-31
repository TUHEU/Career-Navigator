import React, { Suspense, lazy } from 'react'
import { Loading } from './ui'
import { Map as MapIcon, RefreshCw } from 'lucide-react'
import type { ComponentProps } from 'react'
import ErrorBoundary from './ErrorBoundary'

// The map engine (~0.8 MB) is loaded only when a map is shown, keeping the first page load fast.
const MapView = lazy(() => import('./MapView'))
export type { MapPoint, MapMarker } from './MapView'
export default function MapSlot(props: ComponentProps<typeof MapView>) {
  const fb = <div className="map-fallback map-error" style={{ minHeight: props.height ?? 420 }}>
    {props.fallback ?? <><MapIcon size={22} /><div><b>Map temporarily unavailable</b><span>Check your connection, then reload the map.</span><button type="button" className="map-retry" onClick={() => location.reload()}><RefreshCw size={14} />Reload map</button></div></>}
  </div>
  return <ErrorBoundary label="map" fallback={fb}><Suspense fallback={<div className="map-shell" style={{ height: props.height ?? 420 }}><Loading /></div>}><MapView {...props} /></Suspense></ErrorBoundary>
}
