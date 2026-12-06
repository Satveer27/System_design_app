import { api, unwrap } from './client'
import type { components } from './schema'

export type PlayerDetail = components['schemas']['PlayerDetail']
export type PlayerMatch = components['schemas']['PlayerMatch']
export type UpcomingFixture = components['schemas']['UpcomingFixture']
export type PlayerStatus = components['schemas']['PlayerStatus']

export function fetchPlayer(playerId: number): Promise<PlayerDetail> {
  return unwrap(api.GET('/api/players/{player_id}', { params: { path: { player_id: playerId } } }))
}
