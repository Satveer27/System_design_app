import { type QueryClient, skipToken, useQuery, useQueryClient } from '@tanstack/react-query'

import { fetchGameweekFixtures } from '@/api/fixtures'
import { fetchPlan, type Plan } from '@/api/plans'
import { fetchPlayers, type PlayerSummary } from '@/api/players'

import { planScope } from './use-plans'

/** A saved Plan with the players it names and its gameweek's deadline. */
export type OpenPlan = { plan: Plan; players: PlayerSummary[]; deadline: string }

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

/** Resolves once no request that changes the Plan is running or queued. */
function planChangesSettled(queryClient: QueryClient, planId: number): Promise<void> {
  const mutations = queryClient.getMutationCache()
  const scopeId = planScope(planId).id
  const isSettled = () =>
    queryClient.isMutating({ predicate: (mutation) => mutation.options.scope?.id === scopeId }) === 0

  return new Promise((resolve) => {
    if (isSettled()) {
      resolve()
      return
    }
    const unsubscribe = mutations.subscribe(() => {
      if (isSettled()) {
        unsubscribe()
        resolve()
      }
    })
  })
}

async function openPlan(planId: number): Promise<OpenPlan> {
  const plan = await fetchPlan(planId)
  const [players, gameweek] = await Promise.all([
    fetchPlanPlayers(plan),
    fetchGameweekFixtures(plan.gameweek),
  ])
  return { plan, players, deadline: gameweek.deadline_time }
}

/**
 * One of the user's Plans with its players. It is read once per visit to the page, after every
 * request that changes the Plan has been answered. Without an ID nothing is read.
 */
export function useOpenPlan(planId: number | null) {
  const queryClient = useQueryClient()

  return useQuery({
    queryKey: ['plans', 'open', planId],
    queryFn:
      planId === null
        ? skipToken
        : async () => {
            await planChangesSettled(queryClient, planId)
            return openPlan(planId)
          },
    staleTime: Infinity,
    gcTime: 0,
  })
}

export type OpenPlanQuery = ReturnType<typeof useOpenPlan>
