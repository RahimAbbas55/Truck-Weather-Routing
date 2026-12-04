// deck.gl layers for the forecast heatmap and the truck's position at the slider hour.

import { ScatterplotLayer, SolidPolygonLayer } from '@deck.gl/layers'

import { RISK_RGB, riskFromIndex } from '../lib/risk'
import type { TruckState } from '../lib/truck'
import type { HeatmapResponse, LngLat } from '../types'
import type { InterleavedProps } from './interleaved'

// Low risk is nearly transparent so the map stays readable; danger stands out.
const RISK_ALPHA = [28, 120, 155, 180, 205]
const COLOR_TRANSITION_MS = 250 // fades between hours instead of snapping

export interface HeatmapCell {
  index: number // position in the heatmap's per-hour arrays
  polygon: LngLat[]
}

// Square polygons around each cell centre. Built once per heatmap, not per slider move.
export function heatmapCells(heatmap: HeatmapResponse): HeatmapCell[] {
  const half = heatmap.cell_degrees / 2
  return heatmap.cells.map(([lng, lat], index) => ({
    index,
    polygon: [
      [lng - half, lat - half],
      [lng + half, lat - half],
      [lng + half, lat + half],
      [lng - half, lat + half],
    ],
  }))
}

// Drawn under the basemap's labels (`labelLayerId`) so place names stay readable.
export function buildHeatmapLayer(
  heatmap: HeatmapResponse,
  cells: HeatmapCell[],
  hour: number,
  labelLayerId?: string,
) {
  const risk = heatmap.risk[hour]
  return new SolidPolygonLayer<HeatmapCell, InterleavedProps>({
    id: 'heatmap',
    beforeId: labelLayerId,
    data: cells,
    pickable: true,
    getPolygon: (cell) => cell.polygon,
    getFillColor: (cell) => [
      ...RISK_RGB[riskFromIndex(risk[cell.index])],
      RISK_ALPHA[risk[cell.index]],
    ],
    // Only colours change with the hour: deck.gl re-uploads one small buffer, not the geometry.
    updateTriggers: { getFillColor: hour },
    transitions: { getFillColor: COLOR_TRANSITION_MS },
  })
}

export function buildTruckLayer(truck: TruckState) {
  return new ScatterplotLayer<TruckState>({
    id: 'truck',
    data: [truck],
    pickable: true,
    getPosition: (d) => d.position,
    getFillColor: [255, 255, 255],
    getLineColor: [2, 132, 199], // sky-600, the selected-route colour
    getRadius: 9,
    getLineWidth: 4,
    radiusUnits: 'pixels',
    lineWidthUnits: 'pixels',
    stroked: true,
    transitions: { getPosition: COLOR_TRANSITION_MS },
  })
}
