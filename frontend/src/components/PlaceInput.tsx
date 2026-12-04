import { type KeyboardEvent, useEffect, useId, useState } from 'react'

import { api, isAbortError } from '../api'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import type { Place } from '../types'

const MIN_QUERY_LENGTH = 2
const DEBOUNCE_MS = 250

interface PlaceInputProps {
  label: string
  placeholder: string
  value: Place | null
  onChange: (place: Place | null) => void
  invalid?: boolean
}

interface SuggestionResult {
  query: string
  places: Place[]
  error?: string
}

// Address autocomplete (accessible combobox). Typing clears the chosen place; picking a
// suggestion sets it, so the form only ever submits real coordinates from the geocoder.
export function PlaceInput({ label, placeholder, value, onChange, invalid }: PlaceInputProps) {
  const inputId = useId()
  const listId = useId()

  // `draft` is the text while the user is editing; null means "show the chosen place".
  const [draft, setDraft] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  const [activeIndex, setActiveIndex] = useState(0)
  const [result, setResult] = useState<SuggestionResult>({ query: '', places: [] })

  const query = draft?.trim() ?? ''
  const debouncedQuery = useDebouncedValue(query, DEBOUNCE_MS)

  useEffect(() => {
    if (debouncedQuery.length < MIN_QUERY_LENGTH) return
    const controller = new AbortController()
    api
      .autosuggest(debouncedQuery, controller.signal)
      .then((places) => setResult({ query: debouncedQuery, places }))
      .catch((error: Error) => {
        if (!isAbortError(error))
          setResult({ query: debouncedQuery, places: [], error: error.message })
      })
    return () => controller.abort() // a newer query replaces this one
  }, [debouncedQuery])

  const searching = query.length >= MIN_QUERY_LENGTH
  const fresh = result.query === query
  const loading = searching && !fresh
  const suggestions = searching && fresh ? result.places : []
  const showList = open && searching
  const activeId = suggestions.length ? `${listId}-${activeIndex}` : undefined

  function select(place: Place) {
    onChange(place)
    setDraft(null)
    setOpen(false)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      if (!suggestions.length) return
      const step = event.key === 'ArrowDown' ? 1 : -1
      setOpen(true)
      setActiveIndex((index) => (index + step + suggestions.length) % suggestions.length)
    } else if (event.key === 'Enter' && showList && suggestions.length) {
      event.preventDefault() // pick the suggestion instead of submitting the form
      select(suggestions[activeIndex] ?? suggestions[0])
    } else if (event.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className="relative">
      <label htmlFor={inputId} className="mb-1 block text-xs font-medium text-slate-400">
        {label}
      </label>
      <input
        id={inputId}
        type="text"
        role="combobox"
        autoComplete="off"
        aria-autocomplete="list"
        aria-expanded={showList}
        aria-controls={listId}
        aria-activedescendant={activeId}
        aria-invalid={invalid || undefined}
        placeholder={placeholder}
        value={draft ?? value?.label ?? ''}
        onChange={(event) => {
          setDraft(event.target.value)
          setActiveIndex(0)
          setOpen(true)
          if (value) onChange(null)
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={handleKeyDown}
        className={`w-full rounded-lg border bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:ring-2 focus:ring-sky-500/30 focus:outline-none ${
          invalid ? 'border-red-500/70' : 'border-slate-700'
        }`}
      />

      {showList && (
        <ul
          id={listId}
          role="listbox"
          className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-lg border border-slate-700 bg-slate-900 py-1 text-sm shadow-xl"
        >
          {loading && <li className="px-3 py-2 text-slate-500">Searching…</li>}
          {!loading && result.error && <li className="px-3 py-2 text-red-400">{result.error}</li>}
          {!loading && !result.error && suggestions.length === 0 && (
            <li className="px-3 py-2 text-slate-500">No matches in the contiguous US</li>
          )}
          {suggestions.map((place, index) => (
            <li
              key={`${place.label}-${place.lat}-${place.lng}`}
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === activeIndex}
              // mousedown, not click: it fires before the input's blur closes the list
              onMouseDown={(event) => {
                event.preventDefault()
                select(place)
              }}
              onMouseEnter={() => setActiveIndex(index)}
              className={`cursor-pointer px-3 py-2 ${
                index === activeIndex ? 'bg-sky-500/15 text-sky-100' : 'text-slate-300'
              }`}
            >
              {place.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
