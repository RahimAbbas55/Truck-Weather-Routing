import { lazy, Suspense, useState } from 'react'

import { TripForm } from './components/TripForm'
import { usePlan } from './hooks/usePlan'
import { formatClock, formatDuration, formatMiles } from './lib/format'
import { RISK_COLORS, RISK_LABELS } from './lib/risk'
import type { PlanRequest } from './types'

// MapLibre + deck.gl are most of the bundle: load them in their own chunk so the form is
// usable immediately while the map downloads in parallel.
const MapView = lazy(() =>
  import('./components/MapView').then((module) => ({ default: module.MapView })),
)

export default function App() {
  const { plan, loading, error, submit } = usePlan()
  // null = follow the recommendation; set when the user picks a route on the map or list.
  const [chosenRouteId, setChosenRouteId] = useState<string | null>(null)
  const selectedRouteId = chosenRouteId ?? plan?.recommended_route_id ?? null

  function handleSubmit(request: PlanRequest) {
    setChosenRouteId(null) // a new plan starts on its recommended route
    void submit(request)
  }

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
          <TripForm loading={loading} onSubmit={handleSubmit} />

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
                <li key={route.id}>
                  <button
                    type="button"
                    onClick={() => setChosenRouteId(route.id)}
                    aria-pressed={route.id === selectedRouteId}
                    className={`w-full rounded-lg border p-3 text-left ${
                      route.id === selectedRouteId
                        ? 'border-sky-500 bg-sky-500/10'
                        : 'border-slate-800 bg-slate-900 hover:border-slate-600'
                    }`}
                  >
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
                  </button>
                </li>
              ))}
              <li className="text-xs text-slate-400">{plan.recommendation_reason}</li>
            </ul>
          )}
        </div>
      </aside>

      <main className="relative flex-1">
        <Suspense
          fallback={
            <div className="flex h-full items-center justify-center bg-slate-900 text-sm text-slate-500">
              Loading map…
            </div>
          }
        >
          <MapView plan={plan} selectedRouteId={selectedRouteId} onSelectRoute={setChosenRouteId} />
        </Suspense>
      </main>
    </div>
  )
}
