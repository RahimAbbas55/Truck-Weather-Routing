import { TripForm } from './components/TripForm'
import { usePlan } from './hooks/usePlan'
import { formatClock, formatDuration, formatMiles } from './lib/format'
import { RISK_COLORS, RISK_LABELS } from './lib/risk'

export default function App() {
  const { plan, loading, error, submit } = usePlan()

  return (
    <div className="flex h-full">
      <aside className="flex w-[380px] shrink-0 flex-col border-r border-slate-800 bg-slate-950">
        <header className="border-b border-slate-800 px-5 py-4">
          <h1 className="text-base font-semibold text-slate-100">Weather-Aware Truck Routing</h1>
          <p className="mt-0.5 text-xs text-slate-400">
            Three truck routes, ranked by forecast risk at each checkpoint.
          </p>
        </header>

        <div className="flex-1 space-y-5 overflow-y-auto px-5 py-5">
          <TripForm loading={loading} onSubmit={submit} />

          {loading && (
            // Fades in only if planning is slow (CSS delay, no timers): HERE occasionally
            // takes 20-30 s on the first request for a new trip.
            <p className="animate-appear-late text-xs text-slate-400 opacity-0">
              Still working: truck routing for long trips can take up to 30 seconds.
            </p>
          )}

          {error && (
            <div
              role="alert"
              className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300"
            >
              {error}
            </div>
          )}

          {/* Temporary result list: replaced by route cards in the next step. */}
          {plan && (
            <ul className="space-y-2 text-sm">
              {plan.routes.map((route) => (
                <li key={route.id} className="rounded-lg border border-slate-800 bg-slate-900 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">
                      Route {route.id}
                      {route.id === plan.recommended_route_id && ' · Recommended'}
                    </span>
                    <span style={{ color: RISK_COLORS[route.max_risk] }}>
                      {RISK_LABELS[route.max_risk]}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-400">
                    {route.via.join(' · ')} — {formatMiles(route.distance_mi)},{' '}
                    {formatDuration(route.duration_s)}, arrives {formatClock(route.arrival)}
                  </p>
                </li>
              ))}
              <li className="text-xs text-slate-400">{plan.recommendation_reason}</li>
            </ul>
          )}
        </div>
      </aside>

      {/* Map goes here in the next step. */}
      <main className="flex flex-1 items-center justify-center bg-slate-900 text-sm text-slate-500">
        Map coming next
      </main>
    </div>
  )
}
