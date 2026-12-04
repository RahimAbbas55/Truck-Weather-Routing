import { type Dispatch, type ReactNode, type SetStateAction, useEffect, useState } from 'react'

import { formatClock, formatMiles } from '../lib/format'
import type { TruckState } from '../lib/truck'
import type { HeatmapResponse } from '../types'

const PLAY_STEP_MS = 450 // one forecast hour per tick while playing

interface ForecastSliderProps {
  heatmap: HeatmapResponse | null
  loading: boolean
  error: string | null
  hour: number
  onHourChange: Dispatch<SetStateAction<number>>
  showHeatmap: boolean
  onShowHeatmapChange: (show: boolean) => void
  truck: TruckState | null
  routeId: string | null
}

// The 0-48 h forecast control. Moving it only re-colours cells already in memory,
// so it never waits on the network.
export function ForecastSlider({
  heatmap,
  loading,
  error,
  hour,
  onHourChange,
  showHeatmap,
  onShowHeatmapChange,
  truck,
  routeId,
}: ForecastSliderProps) {
  const [playing, setPlaying] = useState(false)
  const lastHour = heatmap ? heatmap.hours - 1 : 0

  useEffect(() => {
    if (!playing || !heatmap) return
    const timer = window.setInterval(
      () => onHourChange((current) => (current >= lastHour ? 0 : current + 1)),
      PLAY_STEP_MS,
    )
    return () => window.clearInterval(timer)
  }, [playing, heatmap, lastHour, onHourChange])

  if (error) {
    return (
      <Panel>
        <p className="text-xs text-red-300">Forecast heatmap unavailable: {error}</p>
      </Panel>
    )
  }

  if (loading || !heatmap) {
    return (
      <Panel>
        <p className="flex items-center gap-2 text-xs text-slate-300">
          <span
            className="h-3 w-3 animate-spin rounded-full border-2 border-slate-500 border-t-sky-400"
            aria-hidden
          />
          Loading 48-hour forecast along the corridor…
        </p>
      </Panel>
    )
  }

  const time = new Date(Date.parse(heatmap.start_hour) + hour * 3_600_000).toISOString()

  return (
    <Panel>
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => setPlaying((value) => !value)}
          aria-label={playing ? 'Pause forecast animation' : 'Play forecast animation'}
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-sky-500 text-white hover:bg-sky-400"
        >
          {playing ? <PauseIcon /> : <PlayIcon />}
        </button>

        <div className="min-w-0 flex-1">
          <div className="flex items-baseline justify-between gap-2 text-xs">
            <span className="font-semibold text-slate-100">
              {hour === 0 ? 'Departure hour' : `+${hour} h`}
              <span className="ml-1.5 font-normal text-slate-400">{formatClock(time)}</span>
            </span>
            <TruckLabel truck={truck} routeId={routeId} />
          </div>
          <input
            type="range"
            min={0}
            max={lastHour}
            step={1}
            value={hour}
            onChange={(event) => {
              setPlaying(false)
              onHourChange(Number(event.target.value))
            }}
            aria-label="Forecast hour after departure"
            aria-valuetext={`${hour} hours after departure, ${formatClock(time)}`}
            className="mt-1.5 w-full cursor-pointer accent-sky-500"
          />
          <div className="flex justify-between text-[10px] text-slate-500">
            <span>0 h</span>
            <span>12 h</span>
            <span>24 h</span>
            <span>36 h</span>
            <span>48 h</span>
          </div>
        </div>
      </div>

      <label className="mt-2 flex w-fit cursor-pointer items-center gap-2 text-xs text-slate-400">
        <input
          type="checkbox"
          checked={showHeatmap}
          onChange={(event) => onShowHeatmapChange(event.target.checked)}
          className="accent-sky-500"
        />
        Show weather risk heatmap
      </label>
    </Panel>
  )
}

function TruckLabel({ truck, routeId }: { truck: TruckState | null; routeId: string | null }) {
  if (!truck || !routeId) return null
  const text =
    truck.status === 'not-departed'
      ? 'Not yet departed'
      : truck.status === 'arrived'
        ? 'Arrived'
        : `Mile ${formatMiles(truck.mile).replace(' mi', '')}`
  return (
    <span className="truncate text-slate-400">
      Truck (Route {routeId}): <span className="text-slate-200">{text}</span>
    </span>
  )
}

function Panel({ children }: { children: ReactNode }) {
  return (
    <div className="pointer-events-auto w-[min(560px,calc(100vw-440px))] min-w-[320px] rounded-xl border border-slate-700/80 bg-slate-950/90 px-4 py-3 shadow-2xl backdrop-blur">
      {children}
    </div>
  )
}

function PlayIcon() {
  return (
    <svg viewBox="0 0 16 16" className="ml-0.5 h-3.5 w-3.5 fill-current" aria-hidden>
      <path d="M4 2.5v11l9-5.5z" />
    </svg>
  )
}

function PauseIcon() {
  return (
    <svg viewBox="0 0 16 16" className="h-3.5 w-3.5 fill-current" aria-hidden>
      <path d="M3.5 2.5h3v11h-3zM9.5 2.5h3v11h-3z" />
    </svg>
  )
}
