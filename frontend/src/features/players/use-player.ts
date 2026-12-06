import { useQuery } from '@tanstack/react-query'

import { fetchPlayer } from '@/api/players'

export function usePlayer(playerId: number) {
  return useQuery({ queryKey: ['players', playerId], queryFn: () => fetchPlayer(playerId) })
}
