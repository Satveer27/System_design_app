import { useMemo } from 'react'

import { useDifficultyGrid } from '@/features/clubs/use-difficulty-grid'

import { buildStorySquad } from './story-squad'
import { useTopPlayers } from './use-top-players'

/** The landing page's squad of real players, built from the top players and their next fixtures. */
export function useStorySquad() {
  const top = useTopPlayers('total_points')
  const grid = useDifficultyGrid()
  const squad = useMemo(
    () => (top.data && grid.data ? buildStorySquad(top.data, grid.data) : undefined),
    [top.data, grid.data],
  )

  return {
    squad,
    isPending: top.isPending || grid.isPending,
    error: top.error ?? grid.error,
    retry: () => {
      if (top.isError) void top.refetch()
      if (grid.isError) void grid.refetch()
    },
  }
}

export type StorySquadQuery = ReturnType<typeof useStorySquad>
