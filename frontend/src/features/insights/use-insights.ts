import { useQuery } from '@tanstack/react-query'

import { fetchOpportunityInsights, fetchPerformanceInsights } from '@/api/insights'

export const PERFORMANCE_WINDOW = 5

export function usePerformanceInsights() {
  return useQuery({
    queryKey: ['insights', 'performance', PERFORMANCE_WINDOW],
    queryFn: () => fetchPerformanceInsights(PERFORMANCE_WINDOW),
  })
}

export function useOpportunityInsights() {
  return useQuery({
    queryKey: ['insights', 'opportunities'],
    queryFn: fetchOpportunityInsights,
  })
}
