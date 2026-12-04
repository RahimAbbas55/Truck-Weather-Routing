// Risk levels in severity order, with the labels and colours used everywhere in the UI
// (route cards, checkpoints, heatmap and legend), so one level always looks the same.

import type { RiskLevel } from '../types'

export const RISK_LEVELS: readonly RiskLevel[] = ['LOW', 'MODERATE', 'HIGH', 'SEVERE', 'NO_TRAVEL']

export const RISK_LABELS: Record<RiskLevel, string> = {
  LOW: 'Low',
  MODERATE: 'Moderate',
  HIGH: 'High',
  SEVERE: 'Severe',
  NO_TRAVEL: 'No Travel',
}

export const RISK_COLORS: Record<RiskLevel, string> = {
  LOW: '#22c55e',
  MODERATE: '#eab308',
  HIGH: '#f97316',
  SEVERE: '#ef4444',
  NO_TRAVEL: '#c026d3',
}

export type Rgb = [number, number, number]

function hexToRgb(hex: string): Rgb {
  const value = Number.parseInt(hex.slice(1), 16)
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255]
}

// deck.gl takes colours as [r, g, b] arrays.
export const RISK_RGB: Record<RiskLevel, Rgb> = Object.fromEntries(
  RISK_LEVELS.map((level) => [level, hexToRgb(RISK_COLORS[level])]),
) as Record<RiskLevel, Rgb>

// The heatmap sends levels as numbers (0 = Low ... 4 = No Travel).
export function riskFromIndex(index: number): RiskLevel {
  return RISK_LEVELS[Math.min(Math.max(index, 0), RISK_LEVELS.length - 1)]
}
