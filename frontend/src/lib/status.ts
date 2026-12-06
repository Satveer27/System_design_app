import type { components } from '@/api/schema'

export type Status = 'ok' | 'warn' | 'bad' | 'idle'

type PlayerStatus = components['schemas']['PlayerStatus']

export const PLAYER_STATUS: Record<PlayerStatus, { status: Status; label: string }> = {
  available: { status: 'ok', label: 'Available' },
  doubtful: { status: 'warn', label: 'Doubtful' },
  injured: { status: 'bad', label: 'Injured' },
  suspended: { status: 'bad', label: 'Suspended' },
  unavailable: { status: 'bad', label: 'Unavailable' },
}
