import { useQuery } from '@tanstack/react-query'

import { fetchDifficultyGrid } from '@/api/fixtures'

const GAMEWEEKS_SHOWN = 5

export function useDifficultyGrid() {
  return useQuery({
    queryKey: ['fixtures', 'difficulty', GAMEWEEKS_SHOWN],
    queryFn: () => fetchDifficultyGrid(GAMEWEEKS_SHOWN),
  })
}
