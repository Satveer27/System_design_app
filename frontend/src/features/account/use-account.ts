import { useMutation, useQueryClient } from '@tanstack/react-query'

import { deleteAccount, updateAccount } from '@/api/account'
import type { Session } from '@/api/auth'
import { reloadSessionIfSignedOut, SESSION_KEY } from '@/features/auth/use-session'

/** Saves a new username or FPL team ID and puts the updated user in the session. */
export function useUpdateAccount() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: updateAccount,
    onSuccess: (user) => {
      queryClient.setQueryData<Session>(SESSION_KEY, (session) => session && { ...session, user })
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
