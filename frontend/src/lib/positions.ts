import type { Position } from '@/api/players'

/** The four positions, from goalkeeper to forward. */
export const POSITIONS: { code: Position; name: string }[] = [
  { code: 'GK', name: 'Goalkeepers' },
  { code: 'DEF', name: 'Defenders' },
  { code: 'MID', name: 'Midfielders' },
  { code: 'FWD', name: 'Forwards' },
]
