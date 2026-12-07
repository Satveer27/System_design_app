import type { TableClub } from '@/api/clubs'
import { useLeagueTable } from '@/features/clubs/use-league-table'

/** Every club in the league table, A to Z. Empty until the table has loaded. */
export function useClubOptions(): TableClub[] {
  const { data } = useLeagueTable()
  const clubs = data?.rows.map((row) => row.club) ?? []
  return clubs.sort((a, b) => a.name.localeCompare(b.name))
}
