import { useQuery } from '@tanstack/react-query'

import { fetchSession } from '@/api/auth'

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
