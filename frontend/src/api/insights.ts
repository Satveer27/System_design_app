import { api, unwrap } from './client'
import type { components } from './schema'

type Schemas = components['schemas']

export type PerformanceInsights = Schemas['PerformanceInsights']
export type PerformanceGap = Schemas['PerformanceGap']
export type OutOfForm = Schemas['OutOfForm']
export type OpportunityInsights = Schemas['OpportunityInsights']
export type StepUp = Schemas['StepUp']
export type CheapBenchOption = Schemas['CheapBenchOption']
export type InjuredPlayer = Schemas['InjuredPlayer']
export type PlayerSummary = Schemas['PlayerSummary']

export function fetchPerformanceInsights(window: number): Promise<PerformanceInsights> {
  return unwrap(api.GET('/api/insights/performance', { params: { query: { window } } }))
}

export function fetchOpportunityInsights(): Promise<OpportunityInsights> {
  return unwrap(api.GET('/api/insights/opportunities'))
}
