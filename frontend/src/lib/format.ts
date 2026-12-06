const MINUS = '−'

/** An FPL game price, for example "£9.4m". */
export function formatPrice(price: number): string {
  return `£${price.toFixed(1)}m`
}

/** A number with its sign written out, for example "+4.6" or "−2.1". */
export function formatSigned(value: number, digits = 1): string {
  const sign = value < 0 ? MINUS : '+'
  return `${sign}${Math.abs(value).toFixed(digits)}`
}
