import { api, unwrap } from './client'
import type { components } from './schema'

export type PlayerDetail = components['schemas']['PlayerDetail']
export type PlayerMatch = components['schemas']['PlayerMatch']
export type UpcomingFixture = components['schemas']['UpcomingFixture']
export type PlayerStatus = components['schemas']['PlayerStatus']
export type PlayerSummary = components['schemas']['PlayerSummary']
export type Position = components['schemas']['PositionCode']
export type TopPlayers = components['schemas']['TopPlayers']
export type TopBy = components['schemas']['TopBy']
export type TopLimit = components['schemas']['TopLimit']

export function fetchPlayer(playerId: number): Promise<PlayerDetail> {
  return unwrap(api.GET('/api/players/{player_id}', { params: { path: { player_id: playerId } } }))
}

/** The best `limit` players in each position, ranked by `by`. */
export function fetchTopPlayers(by: TopBy, limit: TopLimit): Promise<TopPlayers> {
  return unwrap(api.GET('/api/players/top', { params: { query: { by, limit } } }))
}
