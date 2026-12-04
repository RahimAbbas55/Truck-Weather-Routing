// Display formatting. Times are shown in the viewer's own time zone.

const clockFormat = new Intl.DateTimeFormat(undefined, {
  weekday: 'short',
  hour: 'numeric',
  minute: '2-digit',
})

const numberFormat = new Intl.NumberFormat()

export function formatDuration(seconds: number): string {
  const totalMinutes = Math.round(seconds / 60)
  const hours = Math.floor(totalMinutes / 60)
  const minutes = totalMinutes % 60
  return hours ? `${hours} h ${String(minutes).padStart(2, '0')} min` : `${minutes} min`
}

// Whole miles, but one decimal under 10 so short risky stretches don't read as "0 mi".
export function formatMiles(miles: number): string {
  const rounded = miles < 10 ? Math.round(miles * 10) / 10 : Math.round(miles)
  return `${numberFormat.format(rounded)} mi`
}

export function formatPounds(pounds: number): string {
  return `${numberFormat.format(Math.round(pounds))} lb`
}

// "Fri 4:47 PM"
export function formatClock(iso: string): string {
  return clockFormat.format(new Date(iso))
}

// Value for an <input type="datetime-local"> in the viewer's time zone: "2026-12-05T08:00".
export function toDateTimeLocal(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  )
}

// The next whole hour from now: a sensible default departure.
export function nextWholeHour(now: Date = new Date()): Date {
  const next = new Date(now)
  next.setMinutes(0, 0, 0)
  next.setHours(next.getHours() + 1)
  return next
}
