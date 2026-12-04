import { RISK_COLORS, RISK_LABELS, RISK_LEVELS } from '../lib/risk'

export function RiskLegend() {
  return (
    <div className="rounded-lg border border-slate-700/80 bg-slate-950/85 px-3 py-2 shadow-lg backdrop-blur">
      <p className="mb-1.5 text-[11px] font-medium tracking-wide text-slate-400 uppercase">Risk</p>
      <ul className="space-y-1">
        {RISK_LEVELS.map((level) => (
          <li key={level} className="flex items-center gap-2 text-xs text-slate-200">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: RISK_COLORS[level] }}
              aria-hidden
            />
            {RISK_LABELS[level]}
          </li>
        ))}
      </ul>
    </div>
  )
}
