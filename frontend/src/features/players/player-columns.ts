import type { PlayerSort, PlayerSummary, SortOrder } from '@/api/players'
import { formatPrice } from '@/lib/format'

export const FPL_SORT: PlayerSort = 'fpl_expected_points_next'

export type PlayerColumn = {
  sort: PlayerSort
  short: string
  full: string
  /** The cell's text, or null when FPL has no value. */
  value: (player: PlayerSummary) => string | null
}

/** The table's stat columns, left to right. Each one is a stat the API can sort by. */
export const PLAYER_COLUMNS: PlayerColumn[] = [
  { sort: 'price', short: 'Price', full: 'FPL game price', value: (player) => formatPrice(player.price) },
  { sort: 'total_points', short: 'Pts', full: 'Total points', value: (player) => String(player.total_points) },
  { sort: 'form', short: 'Form', full: 'Form', value: (player) => player.form.toFixed(1) },
  {
    sort: FPL_SORT,
    short: 'FPL',
    full: "FPL's expected points for the next gameweek",
    value: (player) => player.fpl_expected_points_next?.toFixed(1) ?? null,
  },
  {
    sort: 'ownership_pct',
    short: 'Own',
    full: 'Owned by this share of managers',
    value: (player) => `${player.ownership_pct.toFixed(1)}%`,
  },
  { sort: 'minutes', short: 'Min', full: 'Minutes played', value: (player) => String(player.minutes) },
  { sort: 'goals_scored', short: 'G', full: 'Goals', value: (player) => String(player.goals_scored) },
  { sort: 'assists', short: 'A', full: 'Assists', value: (player) => String(player.assists) },
  {
    sort: 'goal_involvements',
    short: 'G+A',
    full: 'Goals plus assists',
    value: (player) => String(player.goals_scored + player.assists),
  },
  { sort: 'expected_goals', short: 'xG', full: 'Expected goals', value: (player) => player.expected_goals.toFixed(2) },
  {
    sort: 'expected_assists',
    short: 'xA',
    full: 'Expected assists',
    value: (player) => player.expected_assists.toFixed(2),
  },
  { sort: 'clean_sheets', short: 'CS', full: 'Clean sheets', value: (player) => String(player.clean_sheets) },
  { sort: 'goals_conceded', short: 'GC', full: 'Goals conceded', value: (player) => String(player.goals_conceded) },
  { sort: 'saves', short: 'Saves', full: 'Saves', value: (player) => String(player.saves) },
  { sort: 'bonus', short: 'Bonus', full: 'Bonus points', value: (player) => String(player.bonus) },
  { sort: 'bps', short: 'BPS', full: 'Bonus points system score', value: (player) => String(player.bps) },
]

const ORDER_WORDS: Record<SortOrder, string> = { desc: 'highest first', asc: 'lowest first' }

/** The sort in words, for example "Total points, highest first". */
export function describeSort(sort: PlayerSort, order: SortOrder): string {
  const column = PLAYER_COLUMNS.find((item) => item.sort === sort)
  return `${column?.full}, ${ORDER_WORDS[order]}`
}
