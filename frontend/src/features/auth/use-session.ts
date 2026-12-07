import { useQuery } from '@tanstack/react-query'

import { fetchSession } from '@/api/session'

export const SESSION_QUERY_KEY = ['session']

/** The signed-in user, or null for a visitor. */
export function useSession() {
  return useQuery({ queryKey: SESSION_QUERY_KEY, queryFn: fetchSession })
}
