import { api, csrfHeader, unwrap } from './client'
import type { components } from './schema'

export type TierList = components['schemas']['TierList']
export type TierListItems = components['schemas']['TierListItems']
export type TierListWrite = components['schemas']['TierListWrite']

/** The signed-in user's Tier Lists. */
export function fetchTierLists(): Promise<TierListItems> {
  return unwrap(api.GET('/api/tier-lists'))
}

/** Saves a new Tier List with the name and tiers. */
export async function createTierList(contents: TierListWrite): Promise<TierList> {
  return unwrap(
    api.POST('/api/tier-lists', {
      params: { header: await csrfHeader() },
      body: contents,
    }),
  )
}

/** Replaces the Tier List's name and tiers. */
export async function updateTierList(
  tierListId: number,
  contents: TierListWrite,
): Promise<TierList> {
  return unwrap(
    api.PUT('/api/tier-lists/{tier_list_id}', {
      params: { path: { tier_list_id: tierListId }, header: await csrfHeader() },
      body: contents,
    }),
  )
}
