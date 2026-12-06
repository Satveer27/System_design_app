import type { PlayerDetail, PlayerMatch } from '@/api/players'

/** One gameweek of a player's season: no matches is a blank, two is a double. */
export type GameweekRow = {
  gameweek: number
  matches: PlayerMatch[]
  points: number
  bps: number
}

/**
 * Every gameweek from the player's first match to the last one before the next gameweek,
 * oldest first.
 */
export function gameweekRows({ gameweeks, upcoming }: PlayerDetail): GameweekRow[] {
  if (gameweeks.length === 0) {
    return []
  }
  const first = gameweeks[0].gameweek
  const lastPlayed = gameweeks[gameweeks.length - 1].gameweek
  const last = upcoming.length > 0 ? Math.max(lastPlayed, upcoming[0].gameweek - 1) : lastPlayed

  return Array.from({ length: last - first + 1 }, (_, offset) => {
    const gameweek = first + offset
    const matches = gameweeks.filter((match) => match.gameweek === gameweek)
    return {
      gameweek,
      matches,
      points: sum(matches.map((match) => match.total_points)),
      bps: sum(matches.map((match) => match.bps)),
    }
  })
}

export function isBlank(row: GameweekRow): boolean {
  return row.matches.length === 0
}

export function isDouble(row: GameweekRow): boolean {
  return row.matches.length > 1
}

function sum(values: number[]): number {
  return values.reduce((total, value) => total + value, 0)
}
