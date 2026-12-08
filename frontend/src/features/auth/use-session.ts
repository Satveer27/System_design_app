import { type QueryClient, useQuery } from '@tanstack/react-query'

import { fetchSession } from '@/api/auth'
import { ApiError } from '@/api/client'

export const SESSION_KEY = ['session']

/** The current session: `data.user` is the signed-in user, or null. */
export function useSession() {
  return useQuery({ queryKey: SESSION_KEY, queryFn: fetchSession })
}

/** True when the session has a signed-in user and is not being read again. */
export function useIsSignedIn(): boolean {
  const session = useSession()
  return !session.isFetching && Boolean(session.data?.user)
}

/** Reloads the session after a 401, so the page sees that the user is signed out. */
export function reloadSessionIfSignedOut(queryClient: QueryClient, error: Error) {
  if (error instanceof ApiError && error.status === 401) {
    void queryClient.invalidateQueries({ queryKey: SESSION_KEY })
  }
}
