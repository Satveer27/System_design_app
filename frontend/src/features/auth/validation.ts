import { ApiError } from '@/api/client'

const MIN_PASSWORD_LENGTH = 10
const MAX_PASSWORD_BYTES = 72
const USERNAME_PATTERN = /^[A-Za-z0-9_]{3,20}$/
const EMAIL_PATTERN = /^\S+@\S+$/

export const LINK_LIFETIME = '15 minutes'

/** A message per field name; a field without a problem has none. */
export type FieldErrors<Field extends string> = Partial<Record<Field, string>>

export function hasErrors(errors: FieldErrors<string>): boolean {
  return Object.values(errors).some(Boolean)
}

export function emailError(email: string): string | undefined {
  return EMAIL_PATTERN.test(email) ? undefined : 'Enter your email address.'
}

export function usernameError(username: string): string | undefined {
  return USERNAME_PATTERN.test(username)
    ? undefined
    : 'Use 3 to 20 letters, digits or underscores.'
}

export function requiredPasswordError(password: string): string | undefined {
  return password ? undefined : 'Enter your password.'
}

export function newPasswordError(password: string): string | undefined {
  if (password.length < MIN_PASSWORD_LENGTH) {
    return `Use at least ${MIN_PASSWORD_LENGTH} characters.`
  }
  if (new TextEncoder().encode(password).length > MAX_PASSWORD_BYTES) {
    return (
      `Use a shorter password. The limit is ${MAX_PASSWORD_BYTES} characters, ` +
      'fewer with accented letters or emoji.'
    )
  }
  return undefined
}

export function confirmPasswordError(password: string, confirmation: string): string | undefined {
  return password === confirmation ? undefined : 'The passwords do not match.'
}

export function hasStatus(error: Error | null, status: number): error is ApiError {
  return error instanceof ApiError && error.status === status
}

/** True when the API refused with the given error code. */
export function hasCode(error: Error | null, code: string): error is ApiError {
  return error instanceof ApiError && error.code === code
}

/**
 * What to tell the user about a failed request: a general message for a failed connection, a 403,
 * a 422 and a server error, the API's own message for any other refusal.
 */
export function failureMessage(error: Error): string {
  if (!(error instanceof ApiError)) {
    return 'The request did not reach the server. Check your connection and try again.'
  }
  if (error.status === 403) return 'The request was refused. Reload the page and try again.'
  if (error.status === 422) return 'Some of these details are not valid. Check them and try again.'
  if (error.status === 429) return 'Too many attempts. Wait a minute, then try again.'
  if (error.status >= 500) return 'The server had a problem. Try again in a moment.'
  return error.message.endsWith('.') ? error.message : `${error.message}.`
}
