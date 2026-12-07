import { api, csrfHeader, unwrap } from './client'
import type { components } from './schema'

type Schemas = components['schemas']

export type Session = Schemas['SessionResponse']
export type User = Schemas['User']
export type SignUpRequest = Schemas['SignUpRequest']
export type ResendVerificationRequest = Schemas['ResendVerificationRequest']
export type SignInRequest = Schemas['PasswordSignInRequest']
export type PasswordResetRequest = Schemas['PasswordResetRequest']
export type PasswordResetConfirmRequest = Schemas['PasswordResetConfirmRequest']
export type ChangePasswordRequest = Schemas['SetPasswordRequest']

export function fetchSession(): Promise<Session> {
  return unwrap(api.GET('/api/session'))
}

export async function signUp(body: SignUpRequest): Promise<void> {
  await unwrap(api.POST('/api/auth/sign-up', { params: { header: await csrfHeader() }, body }))
}

export async function resendVerification(body: ResendVerificationRequest): Promise<void> {
  await unwrap(
    api.POST('/api/auth/sign-up/resend', { params: { header: await csrfHeader() }, body }),
  )
}

export async function signIn(body: SignInRequest): Promise<User> {
  return unwrap(api.POST('/api/auth/sign-in', { params: { header: await csrfHeader() }, body }))
}

export async function requestPasswordReset(body: PasswordResetRequest): Promise<void> {
  await unwrap(
    api.POST('/api/auth/password-reset', { params: { header: await csrfHeader() }, body }),
  )
}

export async function confirmPasswordReset(body: PasswordResetConfirmRequest): Promise<void> {
  await unwrap(
    api.POST('/api/auth/password-reset/confirm', { params: { header: await csrfHeader() }, body }),
  )
}

export async function signOut(): Promise<void> {
  await unwrap(api.POST('/api/auth/sign-out', { params: { header: await csrfHeader() } }))
}

export async function changePassword(body: ChangePasswordRequest): Promise<void> {
  await unwrap(api.PUT('/api/me/password', { params: { header: await csrfHeader() }, body }))
}
