import { useState } from 'react'

import type { Favourites } from '@/api/favourites'

/** `current` followed by the items of `earlier` that it no longer has. */
function withEarlier<Item extends { id: number }>(current: Item[], earlier: Item[]): Item[] {
  const removed = earlier.filter((item) => !current.some((other) => other.id === item.id))
  return [...current, ...removed]
}

/** `favourites` with the players and clubs that only `listed` has, each list in name order. */
function listedWith(favourites: Favourites, listed: Favourites): Favourites {
  return {
    ...favourites,
    players: withEarlier(favourites.players, listed.players).sort((a, b) =>
      a.web_name.localeCompare(b.web_name, 'en'),
    ),
    clubs: withEarlier(favourites.clubs, listed.clubs).sort((a, b) =>
      a.name.localeCompare(b.name, 'en'),
    ),
  }
}

/**
 * The players and clubs the Favourites page lists, in name order: the user's Favourites and
 * every one removed since the page opened.
 */
export function useListedFavourites(favourites: Favourites): Favourites {
  const [state, setState] = useState(() => ({
    source: favourites,
    listed: listedWith(favourites, favourites),
  }))

  if (state.source !== favourites) {
    setState({ source: favourites, listed: listedWith(favourites, state.listed) })
  }
  return state.listed
}
