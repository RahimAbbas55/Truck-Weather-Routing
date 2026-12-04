import { useCallback, useEffect, useRef, useState } from 'react'

import { api, isAbortError } from '../api'
import type { PlanRequest, PlanResponse } from '../types'

interface PlanState {
  plan: PlanResponse | null
  request: PlanRequest | null // the request that produced `plan`
  loading: boolean
  error: string | null
}

// Runs trip plans. A new plan cancels one still in flight, and the previous result stays
// on screen while the next one loads.
export function usePlan() {
  const [state, setState] = useState<PlanState>({
    plan: null,
    request: null,
    loading: false,
    error: null,
  })
  const controllerRef = useRef<AbortController | null>(null)

  useEffect(() => () => controllerRef.current?.abort(), [])

  const submit = useCallback(async (request: PlanRequest) => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    setState((current) => ({ ...current, loading: true, error: null }))

    try {
      const plan = await api.plan(request, controller.signal)
      setState({ plan, request, loading: false, error: null })
    } catch (error) {
      if (isAbortError(error)) return
      const message = error instanceof Error ? error.message : 'Something went wrong.'
      setState((current) => ({ ...current, loading: false, error: message }))
    }
  }, [])

  return { ...state, submit }
}
