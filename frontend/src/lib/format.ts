const MINUS = '−'

const dateTime = new Intl.DateTimeFormat('en-GB', {
  weekday: 'short',
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
})

const day = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })

const time = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit' })

/** An FPL game price in £m, for example "£9.4m". */
export function formatPrice(price: number): string {
  return `£${price.toFixed(1)}m`
}

/** A sum in £m that can be negative, for example "£2.5m" or "−£1.2m". */
export function formatMoney(amount: number): string {
  return amount < 0 ? `${MINUS}${formatPrice(-amount)}` : formatPrice(amount)
}

/** A number to one decimal place with its sign written out, for example "+4.6" or "−2.1". */
export function formatSigned(value: number): string {
  const sign = value < 0 ? MINUS : '+'
  return `${sign}${Math.abs(value).toFixed(1)}`
}

/** Points taken away, for example "−8 pts", or "0 pts" when none are. */
export function formatPointsLost(points: number): string {
  return points === 0 ? '0 pts' : `${MINUS}${points} pts`
}

/** A date and time in the visitor's time zone, for example "Sat 12 Dec, 17:30". */
export function formatDateTime(iso: string): string {
  return dateTime.format(new Date(iso))
}

/** A day in the visitor's time zone, for example "Sat 12 Dec". */
export function formatDay(iso: string): string {
  return day.format(new Date(iso))
}

/** A time of day in the visitor's time zone, for example "17:30". */
export function formatTime(iso: string): string {
  return time.format(new Date(iso))
}

/** "H" for a home fixture, "A" for an away one. */
export function venue(wasHome: boolean): string {
  return wasHome ? 'H' : 'A'
}

export function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return `${count} ${count === 1 ? singular : pluralForm}`
}
