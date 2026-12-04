import { useEffect, useState } from 'react'

// `value`, but only after it has stopped changing for `delayMs`.
// Used so autocomplete asks the server once the user pauses typing, not on every keystroke.
export function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value)

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs)
    return () => window.clearTimeout(timer)
  }, [value, delayMs])

  return debounced
}
