import 'maplibre-gl/dist/maplibre-gl.css'

import type { PickingInfo } from '@deck.gl/core'
import { useEffect, useMemo, useRef, useState } from 'react'
import MapGL, { type MapEvent, type MapRef, NavigationControl } from 'react-map-gl/maplibre'

import { truckAt } from '../lib/truck'
import { buildHeatmapLayer, buildTruckLayer, heatmapCells } from '../map/heatmapLayers'
import { buildRouteLayers, type CheckpointDatum, planBounds } from '../map/routeLayers'
import { makeTooltip } from '../map/tooltips'
import type { HeatmapResponse, PlanResponse, RouteOption } from '../types'
import { DeckOverlay } from './DeckOverlay'
import { ForecastSlider } from './ForecastSlider'
import { RiskLegend } from './RiskLegend'

// OpenFreeMap "Positron": free, no key, and a muted light style so risk colours stand out
// while place names stay readable. Its tiles load in ~60-100 ms; CARTO's took 5-8 s.
const BASEMAP_STYLE = 'https://tiles.openfreemap.org/styles/positron'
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
  // First label layer of the basemap; our heatmap and route lines are drawn under it.
  // Layers wait for it so they are never inserted before the style has loaded.
  const [labelLayerId, setLabelLayerId] = useState<string | null>(null)

  function handleLoad(event: MapEvent) {
    const firstLabel = event.target.getStyle().layers.find((layer) => layer.type === 'symbol')
    setLabelLayerId(firstLabel?.id ?? '')
  }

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
  const mapReady = labelLayerId !== null
  const beforeId = labelLayerId || undefined
  const routeLayers = useMemo(
    () =>
      mapReady && plan && selectedRouteId ? buildRouteLayers(plan, selectedRouteId, beforeId) : [],
    [mapReady, plan, selectedRouteId, beforeId],
  )
  const cells = useMemo(() => (heatmap ? heatmapCells(heatmap) : []), [heatmap])
  const heatmapLayer = useMemo(
    () =>
      mapReady && heatmap && showHeatmap ? buildHeatmapLayer(heatmap, cells, hour, beforeId) : null,
    [mapReady, heatmap, cells, hour, showHeatmap, beforeId],
  )
  const truck = useMemo(
    () =>
      heatmap && selectedRoute
        ? truckAt(selectedRoute, Date.parse(heatmap.start_hour) + hour * HOUR_MS)
        : null,
    [heatmap, selectedRoute, hour],
  )
  const truckLayer = useMemo(
    () => (mapReady && truck ? buildTruckLayer(truck) : null),
    [mapReady, truck],
  )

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
        initialViewState={CONTIGUOUS_US_VIEW}
        mapStyle={BASEMAP_STYLE}
        style={{ width: '100%', height: '100%' }}
        onLoad={handleLoad}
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
        // Bottom centre, where the slider appears later: clear of the legend at any width.
        <div className="pointer-events-none absolute inset-x-0 bottom-8 flex justify-center px-3">
          <p className="rounded-full border border-slate-700 bg-slate-950/85 px-4 py-1.5 text-xs text-slate-300 backdrop-blur">
            Enter a trip to see routes and weather risk
          </p>
        </div>
      )}
    </div>
  )
}
