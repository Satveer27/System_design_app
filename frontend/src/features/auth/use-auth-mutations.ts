import { useMutation, useQueryClient } from '@tanstack/react-query'

import {
  changePassword,
  confirmPasswordReset,
  requestPasswordReset,
  resendVerification,
  signIn,
  signOut,
  signUp,
} from '@/api/auth'

import { SESSION_KEY } from './use-session'

function useRefetchSession() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: SESSION_KEY })
}

export function useSignUp() {
  return useMutation({ mutationFn: signUp })
}

export function useResendVerification() {
  return useMutation({ mutationFn: resendVerification })
}

/** Signs in. Succeeds once the session has been read again. */
export function useSignIn() {
  return useMutation({ mutationFn: signIn, onSuccess: useRefetchSession() })
}

/** Signs out. Succeeds once the session has been read again. */
export function useSignOut() {
  return useMutation({ mutationFn: signOut, onSuccess: useRefetchSession() })
}

export function useRequestPasswordReset() {
  return useMutation({ mutationFn: requestPasswordReset })
}

/** Sets a new password from a reset link. Reads the session again in the background. */
export function useConfirmPasswordReset() {
  const refetchSession = useRefetchSession()
  return useMutation({
    mutationFn: confirmPasswordReset,
    onSuccess: () => void refetchSession(),
  })
}

/** Changes the password. Reads the session again in the background after each attempt. */
export function useChangePassword() {
  const refetchSession = useRefetchSession()
  return useMutation({
    mutationFn: changePassword,
    onSettled: () => void refetchSession(),
  })
}
