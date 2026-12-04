import 'maplibre-gl/dist/maplibre-gl.css'

import type { PickingInfo } from '@deck.gl/core'
import { useEffect, useMemo, useRef } from 'react'
import MapGL, { type MapRef, NavigationControl } from 'react-map-gl/maplibre'

import { maplibre } from '../map/maplibreWorker'
import { buildRouteLayers, type CheckpointDatum, planBounds } from '../map/routeLayers'
import { getTooltip } from '../map/tooltips'
import type { PlanResponse, RouteOption } from '../types'
import { DeckOverlay } from './DeckOverlay'
import { RiskLegend } from './RiskLegend'

// Free CARTO basemap, no key needed. Dark so risk colours stand out.
const BASEMAP_STYLE = 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json'
const CONTIGUOUS_US_VIEW = { longitude: -98.5, latitude: 39.5, zoom: 3.6 }
const FIT_PADDING = 60
const PICKING_RADIUS_PX = 6 // route lines are thin: make them easy to hover and click

interface MapViewProps {
  plan: PlanResponse | null
  selectedRouteId: string | null
  onSelectRoute: (routeId: string) => void
}

export function MapView({ plan, selectedRouteId, onSelectRoute }: MapViewProps) {
  const mapRef = useRef<MapRef>(null)

  // Frame every route whenever a new plan arrives.
  useEffect(() => {
    if (!plan) return
    mapRef.current?.fitBounds(planBounds(plan), { padding: FIT_PADDING, duration: 800 })
  }, [plan])

  const layers = useMemo(
    () => (plan && selectedRouteId ? buildRouteLayers(plan, selectedRouteId) : []),
    [plan, selectedRouteId],
  )

  // Clicking a route, or any of its checkpoints, selects that route.
  function handleClick({ layer, object }: PickingInfo) {
    if (!object) return
    if (layer?.id === 'routes') onSelectRoute((object as RouteOption).id)
    if (layer?.id === 'checkpoints') onSelectRoute((object as CheckpointDatum).route.id)
  }

  return (
    <div className="relative h-full w-full">
      <MapGL
        ref={mapRef}
        mapLib={maplibre}
        initialViewState={CONTIGUOUS_US_VIEW}
        mapStyle={BASEMAP_STYLE}
        style={{ width: '100%', height: '100%' }}
      >
        <NavigationControl position="top-right" showCompass={false} />
        <DeckOverlay
          layers={layers}
          getTooltip={getTooltip}
          onClick={handleClick}
          pickingRadius={PICKING_RADIUS_PX}
        />
      </MapGL>

      <div className="pointer-events-none absolute bottom-8 left-3">
        <RiskLegend />
      </div>

      {!plan && (
        <div className="pointer-events-none absolute inset-x-0 top-4 flex justify-center">
          <p className="rounded-full border border-slate-700 bg-slate-950/85 px-4 py-1.5 text-xs text-slate-300 backdrop-blur">
            Enter a trip to see routes and weather risk
          </p>
        </div>
      )}
    </div>
  )
}
