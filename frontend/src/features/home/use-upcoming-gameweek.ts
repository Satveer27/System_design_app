import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'

import { ApiError } from '@/api/client'
import { fetchGameweekFixtures, type GameweekFixtures } from '@/api/fixtures'

export const LAST_GAMEWEEK = 38
const REFETCH_AFTER_DEADLINE_MS = 1000
const LONGEST_TIMEOUT_MS = 2 ** 31 - 1

export function deadlineHasPassed(gameweek: GameweekFixtures, now = Date.now()): boolean {
  return Date.parse(gameweek.deadline_time) <= now
}

/** The API's next gameweek, or the first later gameweek whose deadline has not passed. */
async function fetchUpcomingGameweek(): Promise<GameweekFixtures> {
  let upcoming = await fetchGameweekFixtures()
  while (deadlineHasPassed(upcoming) && upcoming.gameweek < LAST_GAMEWEEK) {
    upcoming = await fetchGameweekFixtures(upcoming.gameweek + 1)
  }
  return upcoming
}

/** The gameweek with the next deadline. Loads the following gameweek when that deadline passes. */
export function useUpcomingGameweek() {
  const query = useQuery({ queryKey: ['fixtures', 'upcoming'], queryFn: fetchUpcomingGameweek })
  const deadline = query.data?.deadline_time
  const { refetch } = query

  useEffect(() => {
    if (deadline === undefined) return
    const msLeft = Date.parse(deadline) - Date.now()
    if (msLeft <= 0) return
    const delay = Math.min(msLeft + REFETCH_AFTER_DEADLINE_MS, LONGEST_TIMEOUT_MS)
    const timer = setTimeout(() => void refetch(), delay)
    return () => clearTimeout(timer)
  }, [deadline, refetch])

  return query
}

export type UpcomingGameweekQuery = ReturnType<typeof useUpcomingGameweek>

/** True when the API has no next gameweek. */
export function seasonIsOver(query: UpcomingGameweekQuery): boolean {
  return query.error instanceof ApiError && query.error.status === 404
}
