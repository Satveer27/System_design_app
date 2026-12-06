import type { PlayerDetail, PlayerStatus } from '@/api/players'
import { DataUpdated } from '@/components/data-updated'
import { StatusIndicator } from '@/components/status-indicator'
import { formatPrice } from '@/lib/format'
import type { Status } from '@/lib/status'

const POSITION_NAMES = { GK: 'goalkeeper', DEF: 'defender', MID: 'midfielder', FWD: 'forward' }

const STATUSES: Record<PlayerStatus, { status: Status; label: string }> = {
  available: { status: 'ok', label: 'Available' },
  doubtful: { status: 'warn', label: 'Doubtful' },
  injured: { status: 'bad', label: 'Injured' },
  suspended: { status: 'bad', label: 'Suspended' },
  unavailable: { status: 'bad', label: 'Unavailable' },
}

export function PlayerHeader({ player }: { player: PlayerDetail }) {
  return (
    <header className="flex flex-col gap-3">
      <p className="font-mono text-xs text-muted-foreground">
        {player.club.short_name} · {player.position}
      </p>
      <h1 className="text-[34px] leading-[1.1] font-semibold tracking-[-0.04em] text-balance">
        {player.first_name} {player.second_name}.{' '}
        <span className="text-subtle">
          {player.club.name} {POSITION_NAMES[player.position]}, {formatPrice(player.price)}.
        </span>
      </h1>
      <PlayerAvailability player={player} />
      <DataUpdated at={player.data_updated_at} />
    </header>
  )
}

function PlayerAvailability({ player }: { player: PlayerDetail }) {
  const { status, label } = STATUSES[player.status]
  const chance = player.chance_of_playing_next_round

  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <StatusIndicator
        status={status}
        label={player.status === 'doubtful' && chance !== null ? `${label}, ${chance}%` : label}
      />
      {player.news && <span className="text-[13px] text-muted-foreground">{player.news}</span>}
    </p>
  )
}
