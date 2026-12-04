import { formatMiles } from '../lib/format'
import { RISK_COLORS, RISK_LABELS, RISK_LEVELS } from '../lib/risk'
import type { RiskMiles } from '../types'

// Share of the route's miles at each risk level, as one stacked bar plus a text summary.
export function RiskBar({ riskMiles }: { riskMiles: RiskMiles }) {
  const total = RISK_LEVELS.reduce((sum, level) => sum + riskMiles[level], 0)
  const segments = RISK_LEVELS.filter((level) => riskMiles[level] > 0)
  // Most dangerous first: that's what the driver needs to read.
  const elevated = segments.filter((level) => level !== 'LOW').reverse()

  const summary = elevated.length
    ? elevated.map((level) => `${formatMiles(riskMiles[level])} ${RISK_LABELS[level]}`).join(' · ')
    : `All ${formatMiles(total)} low risk`

  return (
    <div>
      <div
        className="flex h-2 overflow-hidden rounded-full bg-slate-800"
        role="img"
        aria-label={`Miles by risk: ${summary}`}
      >
        {segments.map((level) => (
          <div
            key={level}
            title={`${RISK_LABELS[level]}: ${formatMiles(riskMiles[level])}`}
            style={{
              width: `${(riskMiles[level] / total) * 100}%`,
              backgroundColor: RISK_COLORS[level],
            }}
          />
        ))}
      </div>
      <p className="mt-1.5 text-xs text-slate-400">{summary}</p>
    </div>
  )
}
