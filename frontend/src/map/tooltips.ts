// Hover tooltips for map objects, rendered by deck.gl as small HTML cards.

import type { PickingInfo } from '@deck.gl/core'

import { formatClock, formatDuration, formatMiles } from '../lib/format'
import { RISK_COLORS, RISK_LABELS } from '../lib/risk'
import type { RouteOption } from '../types'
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

export function getTooltip({ layer, object }: PickingInfo) {
  if (!object || !layer) return null
  let html: string | null = null
  if (layer.id === 'checkpoints') html = checkpointHtml(object as CheckpointDatum)
  else if (layer.id === 'routes') html = routeHtml(object as RouteOption)
  else if (layer.id === 'endpoints')
    html = (object as EndpointDatum).kind === 'origin' ? 'Origin' : 'Destination'
  return html ? { html, style: TOOLTIP_STYLE } : null
}
