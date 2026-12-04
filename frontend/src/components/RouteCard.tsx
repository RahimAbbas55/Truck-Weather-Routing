import { formatClock, formatDuration, formatMiles } from '../lib/format'
import { RISK_COLORS, RISK_LABELS } from '../lib/risk'
import type { RouteOption } from '../types'
import { RiskBar } from './RiskBar'

interface RouteCardProps {
  route: RouteOption
  recommended: boolean
  selected: boolean
  onSelect: () => void
}

export function RouteCard({ route, recommended, selected, onSelect }: RouteCardProps) {
  const riskColor = RISK_COLORS[route.max_risk]

  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={selected}
      className={`w-full rounded-xl border p-3.5 text-left transition-colors focus-visible:ring-2 focus-visible:ring-sky-500/50 focus-visible:outline-none ${
        selected
          ? 'border-sky-500 bg-sky-500/10'
          : 'border-slate-800 bg-slate-900 hover:border-slate-600'
      }`}
    >
      <div className="flex items-center gap-2">
        <span className="text-sm font-semibold text-slate-100">Route {route.id}</span>
        {recommended && (
          <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-medium text-emerald-300">
            Recommended
          </span>
        )}
        <span
          className="ml-auto rounded-full px-2 py-0.5 text-[11px] font-medium"
          style={{ color: riskColor, backgroundColor: `${riskColor}22` }}
          title="Highest risk level on this route"
        >
          {route.max_risk === 'LOW' ? 'Low risk' : `Up to ${RISK_LABELS[route.max_risk]}`}
        </span>
      </div>

      <p className="mt-1 truncate text-xs text-slate-400">
        {route.via.length ? `via ${route.via.join(' · ')}` : 'Local roads'}
        {route.is_generated && (
          <span
            className="ml-1.5 text-slate-500"
            title="The routing service returned fewer than three routes, so this one was found by routing through a detour point."
          >
            · detour alternative
          </span>
        )}
      </p>

      <dl className="mt-3 grid grid-cols-3 gap-2 text-xs">
        <Stat label="Distance" value={formatMiles(route.distance_mi)} />
        <Stat label="Drive time" value={formatDuration(route.duration_s)} />
        <Stat label="Arrives" value={formatClock(route.arrival)} />
      </dl>

      <div className="mt-3">
        <RiskBar riskMiles={route.risk_miles} />
      </div>
    </button>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-medium text-slate-200">{value}</dd>
    </div>
  )
}
