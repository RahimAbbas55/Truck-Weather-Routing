import { type FormEvent, useState } from 'react'

import { formatPounds, nextWholeHour, toDateTimeLocal } from '../lib/format'
import type { CheckpointInterval, Place, PlanRequest } from '../types'
import { PlaceInput } from './PlaceInput'

const INTERVALS: readonly CheckpointInterval[] = [10, 25, 50]
const MAX_DAYS_AHEAD = 7 // the backend only accepts departures with a forecast
const MAX_WEIGHT_LB = 150_000
const HOUR_MS = 60 * 60 * 1000

type Field = 'origin' | 'destination' | 'departure' | 'weight'
type FormErrors = Partial<Record<Field, string>>

interface TripFormProps {
  loading: boolean
  onSubmit: (request: PlanRequest) => void
}

export function TripForm({ loading, onSubmit }: TripFormProps) {
  const [origin, setOrigin] = useState<Place | null>(null)
  const [destination, setDestination] = useState<Place | null>(null)
  const [departure, setDeparture] = useState(() => toDateTimeLocal(nextWholeHour()))
  const [weight, setWeight] = useState('40000')
  const [interval, setCheckpointInterval] = useState<CheckpointInterval>(25)
  const [errors, setErrors] = useState<FormErrors>({})
  const [bounds] = useState(() => ({
    min: toDateTimeLocal(new Date()),
    max: toDateTimeLocal(new Date(Date.now() + MAX_DAYS_AHEAD * 24 * HOUR_MS)),
  }))

  function clearError(field: Field) {
    setErrors((current) => ({ ...current, [field]: undefined }))
  }

  function validate(): FormErrors {
    const found: FormErrors = {}
    if (!origin) found.origin = 'Choose a starting point from the suggestions.'
    if (!destination) found.destination = 'Choose a destination from the suggestions.'

    const departureTime = new Date(departure).getTime()
    const now = Date.now()
    if (Number.isNaN(departureTime)) found.departure = 'Enter a departure date and time.'
    else if (departureTime < now - HOUR_MS) found.departure = "Departure can't be in the past."
    else if (departureTime > now + MAX_DAYS_AHEAD * 24 * HOUR_MS)
      found.departure = `Departure must be within the next ${MAX_DAYS_AHEAD} days (forecast range).`

    const pounds = Number(weight)
    if (!weight || !Number.isFinite(pounds) || pounds < 1 || pounds > MAX_WEIGHT_LB)
      found.weight = `Enter a load between 1 and ${formatPounds(MAX_WEIGHT_LB)}.`
    return found
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validate()
    setErrors(found)
    if (Object.keys(found).length || !origin || !destination) return
    onSubmit({
      origin,
      destination,
      departure: new Date(departure).toISOString(),
      weight_lb: Number(weight),
      interval_mi: interval,
    })
  }

  function swapPlaces() {
    setOrigin(destination)
    setDestination(origin)
    setErrors((current) => ({ ...current, origin: undefined, destination: undefined }))
  }

  const inputClass =
    'w-full rounded-lg border bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-sky-500 focus:ring-2 focus:ring-sky-500/30 focus:outline-none [color-scheme:dark]'
  const borderClass = (field: Field) => (errors[field] ? 'border-red-500/70' : 'border-slate-700')

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <div className="space-y-2">
        <PlaceInput
          label="From"
          placeholder="City, address or place"
          value={origin}
          invalid={Boolean(errors.origin)}
          onChange={(place) => {
            setOrigin(place)
            clearError('origin')
          }}
        />
        <FieldError message={errors.origin} />

        <div className="flex justify-end">
          <button
            type="button"
            onClick={swapPlaces}
            className="rounded-md px-2 py-0.5 text-xs text-slate-400 hover:bg-slate-800 hover:text-slate-200"
            aria-label="Swap origin and destination"
          >
            ⇅ Swap
          </button>
        </div>

        <PlaceInput
          label="To"
          placeholder="City, address or place"
          value={destination}
          invalid={Boolean(errors.destination)}
          onChange={(place) => {
            setDestination(place)
            clearError('destination')
          }}
        />
        <FieldError message={errors.destination} />
      </div>

      <div>
        <label htmlFor="departure" className="mb-1 block text-xs font-medium text-slate-400">
          Departure
        </label>
        <input
          id="departure"
          type="datetime-local"
          value={departure}
          min={bounds.min}
          max={bounds.max}
          aria-invalid={Boolean(errors.departure) || undefined}
          onChange={(event) => {
            setDeparture(event.target.value)
            clearError('departure')
          }}
          className={`${inputClass} ${borderClass('departure')}`}
        />
        <FieldError message={errors.departure} />
      </div>

      <div>
        <label htmlFor="weight" className="mb-1 block text-xs font-medium text-slate-400">
          Load weight (lb)
        </label>
        <input
          id="weight"
          type="number"
          inputMode="numeric"
          min={1}
          max={MAX_WEIGHT_LB}
          step={500}
          value={weight}
          aria-invalid={Boolean(errors.weight) || undefined}
          aria-describedby="weight-hint"
          onChange={(event) => {
            setWeight(event.target.value)
            clearError('weight')
          }}
          className={`${inputClass} ${borderClass('weight')}`}
        />
        <FieldError message={errors.weight} />
        <p id="weight-hint" className="mt-1 text-xs text-slate-500">
          Wind risk rises for loads over 30,000 lb and 40,000 lb.
        </p>
      </div>

      <fieldset>
        <legend className="mb-1 text-xs font-medium text-slate-400">
          Weather checkpoint every
        </legend>
        <div className="grid grid-cols-3 gap-1 rounded-lg border border-slate-700 bg-slate-900 p-1">
          {INTERVALS.map((miles) => (
            <label
              key={miles}
              className={`cursor-pointer rounded-md py-1.5 text-center text-sm transition-colors has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-sky-500/50 ${
                interval === miles
                  ? 'bg-sky-500 font-medium text-white'
                  : 'text-slate-300 hover:bg-slate-800'
              }`}
            >
              <input
                type="radio"
                name="interval"
                value={miles}
                checked={interval === miles}
                onChange={() => setCheckpointInterval(miles)}
                className="sr-only"
              />
              {miles} mi
            </label>
          ))}
        </div>
      </fieldset>

      <button
        type="submit"
        disabled={loading}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-sky-400 disabled:cursor-wait disabled:opacity-70"
      >
        {loading && (
          <span
            className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
            aria-hidden
          />
        )}
        {loading ? 'Planning routes…' : 'Plan safest route'}
      </button>
    </form>
  )
}

function FieldError({ message }: { message?: string }) {
  if (!message) return null
  return (
    <p role="alert" className="mt-1 text-xs text-red-400">
      {message}
    </p>
  )
}
