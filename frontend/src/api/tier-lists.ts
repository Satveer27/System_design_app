import { api, csrfHeader, unwrap } from './client'
import type { components } from './schema'

export type TierList = components['schemas']['TierList']
export type TierListItems = components['schemas']['TierListItems']
export type TierListWrite = components['schemas']['TierListWrite']
export type ShareLink = components['schemas']['ShareLink']
export type SharedTierList = components['schemas']['SharedTierList']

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

/** Makes the Tier List readable by anyone with its share link, and returns the link. */
export async function startSharingTierList(tierListId: number): Promise<ShareLink> {
  return unwrap(
    api.POST('/api/tier-lists/{tier_list_id}/share', {
      params: { path: { tier_list_id: tierListId }, header: await csrfHeader() },
    }),
  )
}

/** Turns the Tier List's share link off. */
export async function stopSharingTierList(tierListId: number): Promise<void> {
  await unwrap(
    api.DELETE('/api/tier-lists/{tier_list_id}/share', {
      params: { path: { tier_list_id: tierListId }, header: await csrfHeader() },
    }),
  )
}

/** The Tier List shared under the token of a share link. Anyone may read it. */
export function fetchSharedTierList(token: string): Promise<SharedTierList> {
  return unwrap(api.GET('/api/shared/tier-lists/{token}', { params: { path: { token } } }))
}
