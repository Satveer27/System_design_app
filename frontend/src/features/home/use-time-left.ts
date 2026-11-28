import { useEffect, useState } from 'react'

const MINUTE = 60_000

/** Days, hours and minutes until `iso`, or null once it has passed. Rechecks every second. */
export function useTimeLeft(iso: string) {
  const [now, setNow] = useState(Date.now)

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])

  const remaining = new Date(iso).getTime() - now
  if (remaining <= 0) return null

  const minutes = Math.floor(remaining / MINUTE)
  return {
    days: Math.floor(minutes / 1440),
    hours: Math.floor(minutes / 60) % 24,
    minutes: minutes % 60,
  }
}
