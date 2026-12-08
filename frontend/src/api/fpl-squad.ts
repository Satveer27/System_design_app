import { api, unwrap } from './client'
import type { components } from './schema'

export type FplSquad = components['schemas']['FplSquad']

/**
 * The squad of the signed-in user's linked FPL team for the gameweek. The API imports it from
 * FPL and stores it on the first request.
 */
export function fetchFplSquad(gameweek: number): Promise<FplSquad> {
  return unwrap(api.GET('/api/me/fpl-squad', { params: { query: { gameweek } } }))
}
