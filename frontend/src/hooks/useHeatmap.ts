import { useEffect, useState } from 'react'

import { api, isAbortError } from '../api'
import type { HeatmapResponse, PlanRequest, PlanResponse } from '../types'

interface HeatmapResult {
  plan: PlanResponse // the plan this result belongs to
  heatmap: HeatmapResponse | null
  error: string | null
}

// Loads the 0-48 h corridor heatmap for the current plan, right after the plan arrives,
// so routes show immediately and the heatmap fills in a moment later.
export function useHeatmap(plan: PlanResponse | null, request: PlanRequest | null) {
  const [result, setResult] = useState<HeatmapResult | null>(null)

  useEffect(() => {
    if (!plan || !request) return
    const controller = new AbortController()
    api
      .heatmap(
        {
          departure: request.departure,
          weight_lb: request.weight_lb,
          routes: plan.routes.map((route) => route.geometry),
        },
        controller.signal,
      )
      .then((heatmap) => setResult({ plan, heatmap, error: null }))
      .catch((error: unknown) => {
        if (isAbortError(error)) return
        const message = error instanceof Error ? error.message : 'Could not load the forecast.'
        setResult({ plan, heatmap: null, error: message })
      })
    return () => controller.abort() // a newer plan replaces this one
  }, [plan, request])

  // Ignore a result that belongs to an older plan.
  const current = result?.plan === plan ? result : null
  return {
    heatmap: current?.heatmap ?? null,
    error: current?.error ?? null,
    loading: Boolean(plan) && !current,
  }
}
