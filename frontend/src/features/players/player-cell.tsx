import type { PlayerSummary } from '@/api/players'
import { PlayerPortrait } from '@/components/player-portrait'
import { FavouriteStar } from '@/features/favourites/favourite-star'

import { PlayerIdentity } from './player-identity'

type PlayerCellProps = { player: PlayerSummary; withFavouriteStar?: boolean }

/** A table's player cell: the Favourite star if asked for, the portrait on wider screens, then the name, club and position. */
export function PlayerCell({ player, withFavouriteStar = false }: PlayerCellProps) {
  return (
    <div className="flex items-center gap-3 max-sm:gap-1">
      {withFavouriteStar && (
        <FavouriteStar
          favourite={{ kind: 'players', item: player }}
          name={player.web_name}
          className="-ml-1.5"
        />
      )}
      <span className="max-sm:hidden">
        <PlayerPortrait code={player.code} name={player.web_name} position={player.position} />
      </span>
      <div className="min-w-0 max-sm:max-w-32">
        <PlayerIdentity player={player} withPosition />
      </div>
    </div>
  )
}
