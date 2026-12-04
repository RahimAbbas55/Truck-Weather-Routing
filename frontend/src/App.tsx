import { lazy, Suspense, useState } from 'react'

import { RouteList } from './components/RouteList'
import { TripForm } from './components/TripForm'
import { useHeatmap } from './hooks/useHeatmap'
import { usePlan } from './hooks/usePlan'
import type { PlanRequest } from './types'

// MapLibre + deck.gl are most of the bundle: load them in their own chunk so the form is
// usable immediately while the map downloads in parallel.
const MapView = lazy(() =>
  import('./components/MapView').then((module) => ({ default: module.MapView })),
)

export default function App() {
  const { plan, request, loading, error, submit } = usePlan()
  const heatmap = useHeatmap(plan, request)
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

          {plan && (
            <RouteList
              plan={plan}
              selectedRouteId={selectedRouteId}
              onSelectRoute={setChosenRouteId}
            />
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
          <MapView
            plan={plan}
            selectedRouteId={selectedRouteId}
            onSelectRoute={setChosenRouteId}
            heatmap={heatmap.heatmap}
            heatmapLoading={heatmap.loading}
            heatmapError={heatmap.error}
          />
        </Suspense>
      </main>
    </div>
  )
}
