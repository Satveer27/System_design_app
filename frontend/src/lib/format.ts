const MINUS = '−'

/** An FPL game price, for example "£9.4m". */
export function formatPrice(price: number): string {
  return `£${price.toFixed(1)}m`
}

/** A number to one decimal place with its sign written out, for example "+4.6" or "−2.1". */
export function formatSigned(value: number): string {
  const sign = value < 0 ? MINUS : '+'
  return `${sign}${Math.abs(value).toFixed(1)}`
}
