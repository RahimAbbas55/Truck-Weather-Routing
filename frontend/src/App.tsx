import { useEffect, useState } from 'react'

import { api, isAbortError } from './api'

// Temporary screen: confirms the frontend can reach Django through the Vite proxy.
export default function App() {
  const [status, setStatus] = useState('checking…')

  useEffect(() => {
    const controller = new AbortController()
    api
      .health(controller.signal)
      .then((response) => setStatus(response.status))
      .catch((error: Error) => {
        if (!isAbortError(error)) setStatus(error.message)
      })
    return () => controller.abort()
  }, [])

  return (
    <main className="flex h-full items-center justify-center">
      <p className="text-sm text-slate-400">
        Backend: <span className="font-medium text-emerald-400">{status}</span>
      </p>
    </main>
  )
}
