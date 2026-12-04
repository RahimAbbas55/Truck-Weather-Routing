// Typed client for the Django API. Every call goes to the same origin (/api/...):
// Vite proxies it to Django in development, and Django serves the app in production.

import type {
  ApiError,
  HeatmapRequest,
  HeatmapResponse,
  Place,
  PlanRequest,
  PlanResponse,
} from './types'

export class ApiRequestError extends Error {
  readonly status: number // 0 when the server could not be reached

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
  }
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init.headers },
    })
  } catch (error) {
    if (isAbortError(error)) throw error // a newer request replaced this one
    throw new ApiRequestError('Could not reach the server. Check your connection and try again.', 0)
  }

  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = (body as ApiError | null)?.detail
    throw new ApiRequestError(detail ?? `Request failed (${response.status}).`, response.status)
  }
  return body as T
}

function post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { method: 'POST', body: JSON.stringify(body), signal })
}

export const api = {
  health: (signal?: AbortSignal) => request<{ status: string }>('health', { signal }),

  autosuggest: async (query: string, signal?: AbortSignal): Promise<Place[]> => {
    const { results } = await request<{ results: Place[] }>(
      `autosuggest?q=${encodeURIComponent(query)}`,
      { signal },
    )
    return results
  },

  plan: (body: PlanRequest, signal?: AbortSignal) => post<PlanResponse>('plan', body, signal),

  heatmap: (body: HeatmapRequest, signal?: AbortSignal) =>
    post<HeatmapResponse>('heatmap', body, signal),
}
