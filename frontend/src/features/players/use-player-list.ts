import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchPlayers } from '@/api/players'

import { type PlayerFilters, toListQuery } from './player-filters'

/** One page of players for the view. A change of view keeps the old page until the new one loads. */
export function usePlayerList(filters: PlayerFilters) {
  const query = toListQuery(filters)

  return useQuery({
    queryKey: ['players', 'list', query],
    queryFn: () => fetchPlayers(query),
    placeholderData: keepPreviousData,
  })
}

export type PlayerListQueryResult = ReturnType<typeof usePlayerList>
