import type { PlayerStatus } from '@/api/players'

import type { Status } from './status'

export const PLAYER_STATUSES: Record<PlayerStatus, { status: Status; label: string }> = {
  available: { status: 'ok', label: 'Available' },
  doubtful: { status: 'warn', label: 'Doubtful' },
  injured: { status: 'bad', label: 'Injured' },
  suspended: { status: 'bad', label: 'Suspended' },
  unavailable: { status: 'bad', label: 'Unavailable' },
}

/** A player's availability in words, with FPL's chance of playing for a doubtful player. */
export function availabilityLabel(status: PlayerStatus, chanceOfPlaying: number | null): string {
  const { label } = PLAYER_STATUSES[status]
  return status === 'doubtful' && chanceOfPlaying !== null ? `${label}, ${chanceOfPlaying}%` : label
}
