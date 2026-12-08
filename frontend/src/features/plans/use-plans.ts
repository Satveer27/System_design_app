import { skipToken, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router'

import { fetchFplSquad, type FplSquad } from '@/api/fpl-squad'
import {
  createPlan,
  deletePlan,
  fetchPlan,
  fetchPlans,
  type Plan,
  type PlanCreate,
  updatePlan,
} from '@/api/plans'
import { useSignedInUser } from '@/features/auth/require-sign-in'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'
import { hasStatus } from '@/features/auth/validation'

/** The most Plans the API keeps for one user and gameweek. */
export const MAX_PLANS_PER_GAMEWEEK = 5

/** The status the API refuses a new Plan with at that limit. */
export const PLAN_LIMIT_STATUS = 409

const PLAN_LISTS_KEY = ['plans', 'list']

/** The mutation scope of one Plan. Requests that change the Plan run one at a time, in order. */
export function planScope(planId: number) {
  return { id: `plan-${planId}` }
}

export function planPath(planId: number): string {
  return `/plans/${planId}`
}

/** The signed-in user's Plans for the gameweek, in the order they were started. */
export function usePlans(gameweek: number | undefined) {
  const userId = useSignedInUser().id

  return useQuery({
    queryKey: [...PLAN_LISTS_KEY, userId, gameweek],
    queryFn: gameweek === undefined ? skipToken : () => fetchPlans(gameweek),
  })
}

export type PlansQuery = ReturnType<typeof usePlans>

/**
 * The handlers every request that changes a Plan shares: `onSuccess` reads the lists of Plans
 * again, and `onError` reloads the session after a 401.
 */
export function usePlanChangeHandlers() {
  const queryClient = useQueryClient()

  return {
    onSuccess: () => queryClient.invalidateQueries({ queryKey: PLAN_LISTS_KEY }),
    onError: (error: Error) => reloadSessionIfSignedOut(queryClient, error),
  }
}

/** Saves a new Plan for the gameweek and opens it. A refusal at the limit reads the Plans again. */
export function useCreatePlan(gameweek: number) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const planChange = usePlanChangeHandlers()

  return useMutation({
    mutationFn: (plan: Omit<PlanCreate, 'gameweek'>) => createPlan({ gameweek, ...plan }),
    onSuccess: (plan) => {
      void planChange.onSuccess()
      void navigate(planPath(plan.id))
    },
    onError: (error) => {
      planChange.onError(error)
      if (hasStatus(error, PLAN_LIMIT_STATUS)) {
        void queryClient.invalidateQueries({ queryKey: PLAN_LISTS_KEY })
      }
    },
  })
}

/** The button that asked for a squad import: the one that starts a Plan, or the comparison's. */
type ImportButton = 'start' | 'comparison'

/**
 * Has the API import the user's FPL squad for the gameweek, unless it is stored already. Its
 * variable is the button that asked. Succeeds once the Plans have been read again, measured
 * against the squad.
 */
export function useImportSquad(gameweek: number) {
  return useMutation<FplSquad, Error, ImportButton>({
    mutationFn: () => fetchFplSquad(gameweek),
    ...usePlanChangeHandlers(),
  })
}

export type SquadImport = ReturnType<typeof useImportSquad>

/**
 * Renames the Plan: reads it, then saves what it read under the new name. Succeeds once the Plans
 * have been read again.
 */
export function useRenamePlan(plan: Plan) {
  return useMutation({
    mutationFn: async (name: string) => {
      const { players, captain_id, vice_captain_id, chip } = await fetchPlan(plan.id)
      return updatePlan(plan.id, { name, players, captain_id, vice_captain_id, chip })
    },
    scope: planScope(plan.id),
    ...usePlanChangeHandlers(),
  })
}

/** Deletes the Plan. Succeeds once the Plans have been read again. */
export function useDeletePlan(plan: Plan) {
  return useMutation({
    mutationFn: () => deletePlan(plan.id),
    scope: planScope(plan.id),
    ...usePlanChangeHandlers(),
  })
}
