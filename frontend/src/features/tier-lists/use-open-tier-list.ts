import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { fetchPlayers, type PlayerSummary } from '@/api/players'
import { createTierList, fetchTierLists, type TierList } from '@/api/tier-lists'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'

import { savesFinished } from './use-autosave'

const FIRST_TIER_LIST = {
  name: 'Tier List 1',
  tiers: ['S', 'A', 'B', 'C', 'D'].map((label) => ({ label, player_ids: [] })),
}
/** The most player IDs the API takes in one request. */
const IDS_PER_REQUEST = 100
const OPEN_TIER_LIST_KEY = ['tier-lists', 'open']

/** A saved Tier List with the players it names. */
export type OpenTierList = { tierList: TierList; players: PlayerSummary[] }

async function fetchTierListPlayers(tierList: TierList): Promise<PlayerSummary[]> {
  const ids = tierList.tiers.flatMap((tier) => tier.player_ids)
  const requests = []
  for (let start = 0; start < ids.length; start += IDS_PER_REQUEST) {
    const batch = ids.slice(start, start + IDS_PER_REQUEST)
    requests.push(fetchPlayers({ ids: batch, limit: batch.length }))
  }
  const players = (await Promise.all(requests)).flatMap((page) => page.items)
  if (players.length !== ids.length) {
    throw new Error('some of its players are not stored')
  }
  return players
}

async function openFirstTierList(): Promise<OpenTierList | null> {
  const { items } = await fetchTierLists()
  const tierList = items.at(0)
  return tierList ? { tierList, players: await fetchTierListPlayers(tierList) } : null
}

/**
 * The user's first Tier List with its players, or null when they have none. It is read once per
 * visit to the page, after any save still running from an earlier visit has finished.
 */
export function useOpenTierList() {
  const queryClient = useQueryClient()

  return useQuery({
    queryKey: OPEN_TIER_LIST_KEY,
    queryFn: async () => {
      await savesFinished(queryClient)
      return openFirstTierList()
    },
    staleTime: Infinity,
    gcTime: 0,
  })
}

/** Saves a first Tier List with five empty tiers and opens it. */
export function useStartTierList() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: () => createTierList(FIRST_TIER_LIST),
    onSuccess: (tierList) => {
      queryClient.setQueryData<OpenTierList>(OPEN_TIER_LIST_KEY, { tierList, players: [] })
    },
    onError: (error) => reloadSessionIfSignedOut(queryClient, error),
  })
}
