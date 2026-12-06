import { useQuery } from '@tanstack/react-query'

import { getOpportunityInsights, getPerformanceInsights } from '@/api/insights'

export const PERFORMANCE_WINDOW = 5

export function usePerformanceInsights() {
  return useQuery({
    queryKey: ['insights', 'performance', PERFORMANCE_WINDOW],
    queryFn: () => getPerformanceInsights(PERFORMANCE_WINDOW),
  })
}

export function useOpportunityInsights() {
  return useQuery({
    queryKey: ['insights', 'opportunities'],
    queryFn: getOpportunityInsights,
  })
}
