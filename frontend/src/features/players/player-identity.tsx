import { Link } from 'react-router'

import type { PlayerSummary } from '@/api/players'
import { ClubCrest } from '@/components/club-crest'
import { StatusIndicator } from '@/components/status-indicator'
import { availabilityLabel, PLAYER_STATUSES } from '@/lib/player-status'
import { cn, FOCUS_RING } from '@/lib/utils'

type PlayerIdentityProps = {
  player: PlayerSummary
  /** Adds the position after the club code. */
  withPosition?: boolean
}

/** A player's name, linked to the player page, over the club's crest and code and any availability flag. */
export function PlayerIdentity({ player, withPosition = false }: PlayerIdentityProps) {
  return (
    <>
      <Link
        to={`/players/${player.id}`}
        className={cn(
          'block w-fit max-w-full truncate rounded-sm font-medium underline-offset-4 hover:underline',
          FOCUS_RING,
        )}
      >
        {player.web_name}
      </Link>
      <span className="flex flex-wrap items-center gap-x-2 font-mono text-[11px] text-muted-foreground">
        <span>
          <ClubCrest club={player.club} className="gap-1" crestClassName="size-3" />
          {withPosition && ` · ${player.position}`}
        </span>
        {player.status !== 'available' && (
          <StatusIndicator
            status={PLAYER_STATUSES[player.status].status}
            label={availabilityLabel(player.status, player.chance_of_playing_next_round)}
          />
        )}
      </span>
    </>
  )
}
