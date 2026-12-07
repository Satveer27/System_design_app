import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchTopPlayers, type TopBy } from '@/api/players'

const PLAYERS_PER_POSITION = 10

/** The ten best players in each position. A change of `by` keeps the old list until the new one loads. */
export function useTopPlayers(by: TopBy) {
  return useQuery({
    queryKey: ['players', 'top', by, PLAYERS_PER_POSITION],
    queryFn: () => fetchTopPlayers(by, PLAYERS_PER_POSITION),
    placeholderData: keepPreviousData,
  })
}

export type TopPlayersQuery = ReturnType<typeof useTopPlayers>
