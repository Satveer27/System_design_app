import { useQuery } from '@tanstack/react-query'

import { fetchLeagueTable } from '@/api/clubs'

export function useLeagueTable() {
  return useQuery({ queryKey: ['clubs', 'table'], queryFn: fetchLeagueTable })
}
