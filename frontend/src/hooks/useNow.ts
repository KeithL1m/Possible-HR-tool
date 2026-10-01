import { useEffect, useState } from 'react'

// Re-renders the calling component periodically so time-relative displays
// (e.g. "2h 14m so far today") stay accurate without a manual refresh.
export function useNow(intervalMs = 60_000): Date {
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), intervalMs)
    return () => clearInterval(timer)
  }, [intervalMs])

  return now
}
