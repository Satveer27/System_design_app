import type { PlayerDetail } from '@/api/players'
import { ClubCrest } from '@/components/club-crest'
import { LastUpdated } from '@/components/last-updated'
import { PlayerPortrait } from '@/components/player-portrait'
import { StatusIndicator } from '@/components/status-indicator'
import { FavouriteStar } from '@/features/favourites/favourite-star'
import { formatPrice } from '@/lib/format'
import { availabilityLabel, PLAYER_STATUSES } from '@/lib/player-status'

const POSITION_NAMES = { GK: 'goalkeeper', DEF: 'defender', MID: 'midfielder', FWD: 'forward' }

export function PlayerHeader({ player }: { player: PlayerDetail }) {
  return (
    <header className="flex flex-col gap-6 sm:flex-row sm:items-end">
      <PlayerPortrait
        size="lg"
        code={player.code}
        name={`${player.first_name} ${player.second_name}`}
        position={player.position}
        loading="eager"
      />
      <div className="flex min-w-0 flex-col gap-3">
        <div className="flex items-center gap-2">
          <p className="font-mono text-xs text-muted-foreground">
            <ClubCrest club={player.club} /> · {player.position}
          </p>
          <FavouriteStar favourite={{ kind: 'players', item: player }} name={player.web_name} />
        </div>
        <h1 className="text-[34px] leading-[1.1] font-semibold tracking-[-0.04em] text-balance">
          {player.first_name} {player.second_name}.{' '}
          <span className="text-subtle">
            {player.club.name} {POSITION_NAMES[player.position]}, {formatPrice(player.price)}.
          </span>
        </h1>
        <PlayerAvailability player={player} />
        <LastUpdated at={player.data_updated_at} />
      </div>
    </header>
  )
}

function PlayerAvailability({ player }: { player: PlayerDetail }) {
  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <StatusIndicator
        status={PLAYER_STATUSES[player.status].status}
        label={availabilityLabel(player.status, player.chance_of_playing_next_round)}
      />
      {player.news && <span className="text-[13px] text-muted-foreground">{player.news}</span>}
    </p>
  )
}
