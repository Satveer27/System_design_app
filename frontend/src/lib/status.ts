import type { PlayerStatus } from '@/api/players'

export type Status = 'ok' | 'warn' | 'bad' | 'idle'

export const PLAYER_STATUS: Record<PlayerStatus, { status: Status; label: string }> = {
  available: { status: 'ok', label: 'Available' },
  doubtful: { status: 'warn', label: 'Doubtful' },
  injured: { status: 'bad', label: 'Injured' },
  suspended: { status: 'bad', label: 'Suspended' },
  unavailable: { status: 'bad', label: 'Unavailable' },
}
