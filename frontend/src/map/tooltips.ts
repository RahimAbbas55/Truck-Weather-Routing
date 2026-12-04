// Hover tooltips for map objects, rendered by deck.gl as small HTML cards.

import type { PickingInfo } from '@deck.gl/core'

import { formatClock, formatDuration, formatMiles } from '../lib/format'
import { RISK_COLORS, RISK_LABELS, riskFromIndex } from '../lib/risk'
import type { TruckState } from '../lib/truck'
import type { HeatmapResponse, RouteOption } from '../types'
import type { HeatmapCell } from './heatmapLayers'
import type { CheckpointDatum, EndpointDatum } from './routeLayers'

const TOOLTIP_STYLE = {
  backgroundColor: 'rgba(2, 6, 23, 0.95)',
  color: '#e2e8f0',
  border: '1px solid #334155',
  borderRadius: '8px',
  padding: '8px 10px',
  fontSize: '12px',
  lineHeight: '1.5',
  maxWidth: '260px',
}

function escapeHtml(text: string): string {
  return text.replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]!,
  )
}

function checkpointHtml({ route, checkpoint }: CheckpointDatum): string {
  const { weather, risk, drivers, load_adjusted: loadAdjusted } = checkpoint
  const reason = drivers.length
    ? `Set by ${drivers.join(' + ')}${loadAdjusted ? ' (raised by load weight)' : ''}`
    : 'All conditions low'
  return `
    <div style="font-weight:600">Route ${route.id} · mile ${Math.round(checkpoint.mile)}</div>
    <div style="color:#94a3b8">Arrives ${escapeHtml(formatClock(checkpoint.eta))}</div>
    <div style="margin:4px 0;font-weight:600;color:${RISK_COLORS[risk]}">${RISK_LABELS[risk]} risk</div>
    <div>Wind ${weather.wind_mph.toFixed(0)} mph <span style="color:#94a3b8">(gusts ${weather.gust_mph.toFixed(0)})</span></div>
    <div>Rain ${weather.rain_in_hr.toFixed(2)} in/hr · Snow ${weather.snow_in_hr.toFixed(2)} in/hr</div>
    <div style="color:#94a3b8;margin-top:2px">${reason}</div>`
}

function routeHtml(route: RouteOption): string {
  const via = route.via.length ? ` via ${escapeHtml(route.via.join(' · '))}` : ''
  return `
    <div style="font-weight:600">Route ${route.id}${via}</div>
    <div>${formatMiles(route.distance_mi)} · ${formatDuration(route.duration_s)}</div>
    <div style="color:#94a3b8">Click to select</div>`
}

function heatmapCellHtml(heatmap: HeatmapResponse, hour: number, { index }: HeatmapCell): string {
  const risk = riskFromIndex(heatmap.risk[hour][index])
  const time = new Date(Date.parse(heatmap.start_hour) + hour * 3_600_000).toISOString()
  return `
    <div style="color:#94a3b8">Forecast ${hour === 0 ? 'at departure hour' : `+${hour} h`} · ${escapeHtml(formatClock(time))}</div>
    <div style="margin:4px 0;font-weight:600;color:${RISK_COLORS[risk]}">${RISK_LABELS[risk]} risk</div>
    <div>Wind ${heatmap.wind_mph[hour][index].toFixed(0)} mph</div>
    <div>Rain ${heatmap.rain_in_hr[hour][index].toFixed(2)} in/hr · Snow ${heatmap.snow_in_hr[hour][index].toFixed(2)} in/hr</div>`
}

function truckHtml(truck: TruckState): string {
  if (truck.status === 'not-departed') return 'Truck at origin (not yet departed)'
  if (truck.status === 'arrived') return 'Truck has arrived'
  return `Truck at mile ${Math.round(truck.mile)}`
}

export interface TooltipContext {
  heatmap: HeatmapResponse | null
  hour: number
}

// Tooltips for every pickable layer. Heatmap cells depend on the slider hour, so the
// tooltip function is built with the current context.
export function makeTooltip({ heatmap, hour }: TooltipContext) {
  return ({ layer, object }: PickingInfo) => {
    if (!object || !layer) return null
    let html: string | null = null
    if (layer.id === 'checkpoints') html = checkpointHtml(object as CheckpointDatum)
    else if (layer.id === 'routes') html = routeHtml(object as RouteOption)
    else if (layer.id === 'truck') html = truckHtml(object as TruckState)
    else if (layer.id === 'heatmap' && heatmap)
      html = heatmapCellHtml(heatmap, hour, object as HeatmapCell)
    else if (layer.id === 'endpoints')
      html = (object as EndpointDatum).kind === 'origin' ? 'Origin' : 'Destination'
    return html ? { html, style: TOOLTIP_STYLE } : null
  }
}
