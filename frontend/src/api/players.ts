import { api, unwrap } from './client'
import type { components, operations } from './schema'

export type PlayerDetail = components['schemas']['PlayerDetail']
export type PlayerMatch = components['schemas']['PlayerMatch']
export type UpcomingFixture = components['schemas']['UpcomingFixture']
export type PlayerStatus = components['schemas']['PlayerStatus']
export type PlayerSummary = components['schemas']['PlayerSummary']
export type Position = components['schemas']['PositionCode']
export type TopPlayers = components['schemas']['TopPlayers']
export type TopBy = components['schemas']['TopBy']
export type TopLimit = components['schemas']['TopLimit']
export type PlayerList = components['schemas']['PlayerList']
export type PlayerSort = components['schemas']['PlayerSort']
export type SortOrder = components['schemas']['SortOrder']
export type PlayerListQuery = NonNullable<
  operations['list_players_api_players_get']['parameters']['query']
>

/** One page of players that pass the filters in `query`, in its sort order. */
export function fetchPlayers(query: PlayerListQuery): Promise<PlayerList> {
  return unwrap(api.GET('/api/players', { params: { query } }))
}

export function fetchPlayer(playerId: number): Promise<PlayerDetail> {
  return unwrap(api.GET('/api/players/{player_id}', { params: { path: { player_id: playerId } } }))
}

/** The best `limit` players in each position, ranked by `by`. */
export function fetchTopPlayers(by: TopBy, limit: TopLimit): Promise<TopPlayers> {
  return unwrap(api.GET('/api/players/top', { params: { query: { by, limit } } }))
}
