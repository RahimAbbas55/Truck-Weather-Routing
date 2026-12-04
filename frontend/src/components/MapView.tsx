import 'maplibre-gl/dist/maplibre-gl.css'

import type { PickingInfo } from '@deck.gl/core'
import { useEffect, useMemo, useRef, useState } from 'react'
import MapGL, { type MapRef, NavigationControl } from 'react-map-gl/maplibre'

import { truckAt } from '../lib/truck'
import { buildHeatmapLayer, buildTruckLayer, heatmapCells } from '../map/heatmapLayers'
import { maplibre } from '../map/maplibreWorker'
import { buildRouteLayers, type CheckpointDatum, planBounds } from '../map/routeLayers'
import { makeTooltip } from '../map/tooltips'
import type { HeatmapResponse, PlanResponse, RouteOption } from '../types'
import { DeckOverlay } from './DeckOverlay'
import { ForecastSlider } from './ForecastSlider'
import { RiskLegend } from './RiskLegend'

// Free CARTO basemap, no key needed. Dark so risk colours stand out.
const BASEMAP_STYLE = 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json'
const CONTIGUOUS_US_VIEW = { longitude: -98.5, latitude: 39.5, zoom: 3.6 }
const FIT_PADDING = { top: 60, left: 60, right: 60, bottom: 150 } // room for the slider
const PICKING_RADIUS_PX = 6 // route lines are thin: make them easy to hover and click
const HOUR_MS = 3_600_000

interface MapViewProps {
  plan: PlanResponse | null
  selectedRouteId: string | null
  onSelectRoute: (routeId: string) => void
  heatmap: HeatmapResponse | null
  heatmapLoading: boolean
  heatmapError: string | null
}

export function MapView({
  plan,
  selectedRouteId,
  onSelectRoute,
  heatmap,
  heatmapLoading,
  heatmapError,
}: MapViewProps) {
  const mapRef = useRef<MapRef>(null)
  const [hour, setHour] = useState(0)
  const [showHeatmap, setShowHeatmap] = useState(true)

  // A new heatmap starts back at the departure hour.
  const [hourFor, setHourFor] = useState(heatmap)
  if (heatmap !== hourFor) {
    setHourFor(heatmap)
    setHour(0)
  }

  // Frame every route whenever a new plan arrives.
  useEffect(() => {
    if (!plan) return
    mapRef.current?.fitBounds(planBounds(plan), { padding: FIT_PADDING, duration: 800 })
  }, [plan])

  const selectedRoute = plan?.routes.find((route) => route.id === selectedRouteId) ?? null

  // Each layer is rebuilt only when its own inputs change: moving the slider touches the
  // heatmap colours and the truck, never the routes or checkpoints.
  const routeLayers = useMemo(
    () => (plan && selectedRouteId ? buildRouteLayers(plan, selectedRouteId) : []),
    [plan, selectedRouteId],
  )
  const cells = useMemo(() => (heatmap ? heatmapCells(heatmap) : []), [heatmap])
  const heatmapLayer = useMemo(
    () => (heatmap && showHeatmap ? buildHeatmapLayer(heatmap, cells, hour) : null),
    [heatmap, cells, hour, showHeatmap],
  )
  const truck = useMemo(
    () =>
      heatmap && selectedRoute
        ? truckAt(selectedRoute, Date.parse(heatmap.start_hour) + hour * HOUR_MS)
        : null,
    [heatmap, selectedRoute, hour],
  )
  const truckLayer = useMemo(() => (truck ? buildTruckLayer(truck) : null), [truck])

  const layers = [heatmapLayer, ...routeLayers, truckLayer] // bottom to top
  const getTooltip = useMemo(() => makeTooltip({ heatmap, hour }), [heatmap, hour])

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

      <div className="pointer-events-none absolute top-3 left-3">
        <RiskLegend />
      </div>

      {plan ? (
        <div className="pointer-events-none absolute inset-x-0 bottom-8 flex justify-center px-3">
          <ForecastSlider
            heatmap={heatmap}
            loading={heatmapLoading}
            error={heatmapError}
            hour={hour}
            onHourChange={setHour}
            showHeatmap={showHeatmap}
            onShowHeatmapChange={setShowHeatmap}
            truck={truck}
            routeId={selectedRouteId}
          />
        </div>
      ) : (
        <div className="pointer-events-none absolute inset-x-0 top-4 flex justify-center">
          <p className="rounded-full border border-slate-700 bg-slate-950/85 px-4 py-1.5 text-xs text-slate-300 backdrop-blur">
            Enter a trip to see routes and weather risk
          </p>
        </div>
      )}
    </div>
  )
}
