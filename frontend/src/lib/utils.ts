import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

/** The keyboard focus ring: 2px in the link colour, 3px from the element. */
export const FOCUS_RING =
  'focus-visible:outline-2 focus-visible:outline-offset-3 focus-visible:outline-ring'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
