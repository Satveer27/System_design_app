import { api, unwrap } from './client'
import type { components } from './schema'

export type LeagueTable = components['schemas']['LeagueTable']
export type LeagueTableRow = components['schemas']['TableRow']
export type FormResult = LeagueTableRow['form'][number]
export type TableClub = LeagueTableRow['club']

export function fetchLeagueTable(): Promise<LeagueTable> {
  return unwrap(api.GET('/api/clubs/table'))
}
