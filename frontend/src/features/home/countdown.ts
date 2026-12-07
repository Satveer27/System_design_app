export type Countdown = { days: number; hours: number; minutes: number; seconds: number }

const SECOND = 1000
const MINUTE = 60 * SECOND
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

/** The time left until `deadline`, or null once it has passed. */
export function countdownTo(deadline: string, now: number): Countdown | null {
  const msLeft = Date.parse(deadline) - now
  if (msLeft <= 0) return null
  return {
    days: Math.floor(msLeft / DAY),
    hours: Math.floor((msLeft % DAY) / HOUR),
    minutes: Math.floor((msLeft % HOUR) / MINUTE),
    seconds: Math.floor((msLeft % MINUTE) / SECOND),
  }
}

/** Two digits, for example "07". */
export function twoDigits(value: number): string {
  return String(value).padStart(2, '0')
}
