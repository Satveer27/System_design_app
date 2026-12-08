import type { FavouriteClub } from '@/api/favourites'
import { ClubCrest } from '@/components/club-crest'

import { FavouriteStar } from './favourite-star'

/** The user's favourite clubs: each one's star, crest, code and name. */
export function FavouriteClubs({ clubs }: { clubs: FavouriteClub[] }) {
  return (
    <ul className="divide-y divide-divider">
      {clubs.map((club) => (
        <li key={club.id} className="flex h-12 items-center gap-2">
          <FavouriteStar
            favourite={{ kind: 'clubs', item: club }}
            name={club.name}
            className="-ml-1.5"
          />
          <ClubCrest club={club} className="gap-2.5 font-medium" crestClassName="size-5" />
          <span className="truncate text-muted-foreground">{club.name}</span>
        </li>
      ))}
    </ul>
  )
}
