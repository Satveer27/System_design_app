import { skipToken, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { createBlankPlan, fetchPlans, type Plan } from '@/api/plans'
import { fetchPlayers, type PlayerSummary } from '@/api/players'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'

const FIRST_PLAN_NAME = 'Plan 1'

/** A saved Plan with the players it names. */
export type OpenPlan = { plan: Plan; players: PlayerSummary[] }

function openPlanKey(gameweek: number | undefined) {
  return ['plans', 'open', gameweek]
}

async function fetchPlanPlayers(plan: Plan): Promise<PlayerSummary[]> {
  if (plan.players.length === 0) {
    return []
  }
  const ids = plan.players.map((player) => player.player_id)
  const { items } = await fetchPlayers({ ids, limit: ids.length })
  if (items.length !== ids.length) {
    throw new Error('some of its players are not stored')
  }
  return items
}

async function openFirstPlan(gameweek: number): Promise<OpenPlan | null> {
  const { items } = await fetchPlans(gameweek)
  const plan = items.at(0)
  return plan ? { plan, players: await fetchPlanPlayers(plan) } : null
}

/**
 * The user's first Plan for the gameweek with its players, or null when they have none.
 * It is read once per visit to the page.
 */
export function useOpenPlan(gameweek: number | undefined) {
  return useQuery({
    queryKey: openPlanKey(gameweek),
    queryFn: gameweek === undefined ? skipToken : () => openFirstPlan(gameweek),
    staleTime: Infinity,
    gcTime: 0,
  })
}

export type OpenPlanQuery = ReturnType<typeof useOpenPlan>

/** Saves a blank first Plan for the gameweek and opens it. */
export function useStartPlan(gameweek: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: () => createBlankPlan(gameweek, FIRST_PLAN_NAME),
    onSuccess: (plan) => {
      queryClient.setQueryData<OpenPlan>(openPlanKey(gameweek), { plan, players: [] })
    },
    onError: (error) => reloadSessionIfSignedOut(queryClient, error),
  })
}
