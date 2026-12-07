import { type QueryClient, useMutation, useQueryClient } from '@tanstack/react-query'

import { deleteAccount, updateAccount } from '@/api/account'
import { ApiError } from '@/api/client'
import type { Session } from '@/api/session'
import { SESSION_QUERY_KEY } from '@/features/auth/use-session'

/** Reloads the session after a 401, so the page sees that the user is signed out. */
function reloadSessionIfSignedOut(queryClient: QueryClient, error: Error) {
  if (error instanceof ApiError && error.status === 401) {
    void queryClient.invalidateQueries({ queryKey: SESSION_QUERY_KEY })
  }
}

/** Saves a new username or FPL team ID and puts the updated user in the session. */
export function useUpdateAccount() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: updateAccount,
    onSuccess: (user) => {
      queryClient.setQueryData<Session>(
        SESSION_QUERY_KEY,
        (session) => session && { ...session, user },
      )
    },
    onError: (error) => reloadSessionIfSignedOut(queryClient, error),
  })
}

export function useDeleteAccount() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: deleteAccount,
    onError: (error) => reloadSessionIfSignedOut(queryClient, error),
  })
}
