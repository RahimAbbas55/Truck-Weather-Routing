// deck.gl layers for the trip plan: route lines, checkpoints and the two trip endpoints.

import { PathLayer, ScatterplotLayer } from '@deck.gl/layers'

import { RISK_RGB, type Rgb } from '../lib/risk'
import type { Checkpoint, LngLat, PlanResponse, RouteOption } from '../types'
import type { InterleavedProps } from './interleaved'

// Colours tuned for the light basemap.
const SELECTED_ROUTE: Rgb = [2, 132, 199] // sky-600
const OTHER_ROUTE: Rgb = [100, 116, 139] // slate-500
const ROUTE_CASING: Rgb = [255, 255, 255] // white edge so the line reads on any heatmap colour
const HOVER: [number, number, number, number] = [15, 23, 42, 70]

export interface CheckpointDatum {
  route: RouteOption
  checkpoint: Checkpoint
  selected: boolean
}

export interface EndpointDatum {
  position: LngLat
  kind: 'origin' | 'destination'
}

// `labelLayerId`: route lines are drawn just under the basemap's place labels so city
// names stay readable. Checkpoints and endpoints stay on top for hovering and clicking.
export function buildRouteLayers(
  plan: PlanResponse,
  selectedRouteId: string,
  labelLayerId?: string,
) {
  // Draw unselected routes first so the selected one is always on top.
  const routes = [...plan.routes].sort(
    (a, b) => Number(a.id === selectedRouteId) - Number(b.id === selectedRouteId),
  )
  const isSelected = (route: RouteOption) => route.id === selectedRouteId

  const checkpoints: CheckpointDatum[] = routes.flatMap((route) =>
    route.checkpoints.map((checkpoint) => ({ route, checkpoint, selected: isSelected(route) })),
  )

  const firstRoute = plan.routes[0]
  const endpoints: EndpointDatum[] = [
    { position: firstRoute.geometry[0], kind: 'origin' },
    { position: firstRoute.geometry[firstRoute.geometry.length - 1], kind: 'destination' },
  ]

  return [
    new PathLayer<RouteOption, InterleavedProps>({
      id: 'route-casing',
      beforeId: labelLayerId,
      data: routes,
      getPath: (route) => route.geometry,
      getColor: ROUTE_CASING,
      getWidth: (route) => (isSelected(route) ? 10 : 6),
      widthUnits: 'pixels',
      capRounded: true,
      jointRounded: true,
      updateTriggers: { getWidth: selectedRouteId },
    }),
    new PathLayer<RouteOption, InterleavedProps>({
      id: 'routes',
      beforeId: labelLayerId,
      data: routes,
      pickable: true,
      autoHighlight: true,
      highlightColor: HOVER,
      getPath: (route) => route.geometry,
      getColor: (route) => (isSelected(route) ? [...SELECTED_ROUTE, 255] : [...OTHER_ROUTE, 200]),
      getWidth: (route) => (isSelected(route) ? 6 : 3.5),
      widthUnits: 'pixels',
      capRounded: true,
      jointRounded: true,
      updateTriggers: { getColor: selectedRouteId, getWidth: selectedRouteId },
    }),
    new ScatterplotLayer<CheckpointDatum>({
      id: 'checkpoints',
      data: checkpoints,
      pickable: true,
      autoHighlight: true,
      highlightColor: HOVER,
      getPosition: (d) => d.checkpoint.position,
      getFillColor: (d) => [...RISK_RGB[d.checkpoint.risk], d.selected ? 255 : 170],
      // Small enough that the selected route line still shows between dense checkpoints.
      getRadius: (d) => (d.selected ? 4.5 : 2.5),
      getLineColor: (d) => (d.selected ? [15, 23, 42, 255] : [15, 23, 42, 120]),
      getLineWidth: (d) => (d.selected ? 1.5 : 1),
      radiusUnits: 'pixels',
      lineWidthUnits: 'pixels',
      stroked: true,
      updateTriggers: {
        getFillColor: selectedRouteId,
        getRadius: selectedRouteId,
        getLineColor: selectedRouteId,
        getLineWidth: selectedRouteId,
      },
    }),
    new ScatterplotLayer<EndpointDatum>({
      id: 'endpoints',
      data: endpoints,
      pickable: true,
      getPosition: (d) => d.position,
      // Origin: white with a dark ring; destination: dark with a white ring.
      getFillColor: (d) => (d.kind === 'origin' ? [255, 255, 255] : [15, 23, 42]),
      getLineColor: (d) => (d.kind === 'origin' ? [15, 23, 42] : [255, 255, 255]),
      getRadius: 8,
      getLineWidth: 3,
      radiusUnits: 'pixels',
      lineWidthUnits: 'pixels',
      stroked: true,
    }),
  ]
}

// [[west, south], [east, north]] around every route, for fitting the camera.
export function planBounds(plan: PlanResponse): [LngLat, LngLat] {
  let [west, south, east, north] = [Infinity, Infinity, -Infinity, -Infinity]
  for (const route of plan.routes) {
    for (const [lng, lat] of route.geometry) {
      west = Math.min(west, lng)
      east = Math.max(east, lng)
      south = Math.min(south, lat)
      north = Math.max(north, lat)
    }
  }
  return [
    [west, south],
    [east, north],
  ]
}
