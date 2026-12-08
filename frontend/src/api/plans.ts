import { api, csrfHeader, unwrap } from './client'
import type { components } from './schema'

export type Plan = components['schemas']['Plan']
export type PlanList = components['schemas']['PlanList']
export type PlanPlayer = components['schemas']['PlanPlayer']
export type PlanProblem = components['schemas']['PlanProblem']
export type PlanUpdate = components['schemas']['PlanUpdate']

/** The signed-in user's Plans for the gameweek. */
export function fetchPlans(gameweek: number): Promise<PlanList> {
  return unwrap(api.GET('/api/plans', { params: { query: { gameweek } } }))
}

/** Saves a new Plan without players for the gameweek. */
export async function createBlankPlan(gameweek: number, name: string): Promise<Plan> {
  return unwrap(
    api.POST('/api/plans', {
      params: { header: await csrfHeader() },
      body: { gameweek, name, start_from: 'blank' },
    }),
  )
}

/** Replaces the Plan's contents. The answer carries the API's verdict on them. */
export async function updatePlan(planId: number, contents: PlanUpdate): Promise<Plan> {
  return unwrap(
    api.PUT('/api/plans/{plan_id}', {
      params: { path: { plan_id: planId }, header: await csrfHeader() },
      body: contents,
    }),
  )
}
