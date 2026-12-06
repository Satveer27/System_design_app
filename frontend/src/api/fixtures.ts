import { api, unwrap } from './client'
import type { components } from './schema'

export type DifficultyGrid = components['schemas']['DifficultyGrid']
export type ClubDifficulty = components['schemas']['ClubDifficulty']
export type DifficultyCell = components['schemas']['DifficultyCell']
export type DifficultyFixture = components['schemas']['DifficultyFixture']

/** Every club's fixtures for `count` gameweeks, starting with the next one. */
export function fetchDifficultyGrid(count: number): Promise<DifficultyGrid> {
  return unwrap(api.GET('/api/fixtures/difficulty', { params: { query: { count } } }))
}
