import { api, unwrap } from './client'

export function getPerformanceInsights(window: number) {
  return unwrap(api.GET('/api/insights/performance', { params: { query: { window } } }))
}

export function getOpportunityInsights() {
  return unwrap(api.GET('/api/insights/opportunities'))
}
