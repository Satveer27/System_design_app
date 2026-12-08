import { useQuery } from '@tanstack/react-query'

import { fetchSharedTierList } from '@/api/tier-lists'

/** The Tier List shared under the token of a share link. */
export function useSharedTierList(token: string) {
  return useQuery({
    queryKey: ['shared-tier-lists', token],
    queryFn: () => fetchSharedTierList(token),
  })
}
