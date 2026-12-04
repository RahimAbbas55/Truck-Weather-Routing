import { useEffect, useRef } from 'react'

import type { PlanResponse } from '../types'
import { RouteCard } from './RouteCard'

interface RouteListProps {
  plan: PlanResponse
  selectedRouteId: string | null
  onSelectRoute: (routeId: string) => void
}

// The recommendation, any warnings, then one card per route (best first).
export function RouteList({ plan, selectedRouteId, onSelectRoute }: RouteListProps) {
  const sectionRef = useRef<HTMLElement>(null)

  // Results appear below the form: bring them into view when a new plan arrives.
  useEffect(() => {
    sectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [plan])

  return (
    <section ref={sectionRef} aria-label="Route options" className="scroll-mt-4 space-y-3">
      <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-3">
        <p className="text-xs font-semibold tracking-wide text-emerald-300 uppercase">
          Recommended: Route {plan.recommended_route_id}
        </p>
        <p className="mt-1 text-sm text-slate-200">{plan.recommendation_reason}</p>
      </div>

      {plan.warnings.map((warning) => (
        <div
          key={warning}
          role="alert"
          className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-3.5 py-2.5 text-sm text-amber-200"
        >
          {warning}
        </div>
      ))}

      <ul className="space-y-2">
        {plan.routes.map((route) => (
          <li key={route.id}>
            <RouteCard
              route={route}
              recommended={route.id === plan.recommended_route_id}
              selected={route.id === selectedRouteId}
              onSelect={() => onSelectRoute(route.id)}
            />
          </li>
        ))}
      </ul>
    </section>
  )
}
