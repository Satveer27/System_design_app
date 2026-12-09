import createClient from 'openapi-fetch'

import type { paths } from './schema'

export const api = createClient<paths>({
  baseUrl: import.meta.env.VITE_API_URL ?? '',
  credentials: 'include',
})

export class ApiError extends Error {
  readonly status: number
  /** The API's machine-readable reason, such as `username_taken`. Undefined when the body has none. */
  readonly code: string | undefined

  constructor(status: number, body: unknown) {
    super(errorMessage(status, body))
    this.name = 'ApiError'
    this.status = status
    this.code = errorCode(body)
  }
}

function errorCode(body: unknown): string | undefined {
  const code = (body as { code?: unknown } | undefined)?.code
  return typeof code === 'string' ? code : undefined
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | undefined)?.detail
  return typeof detail === 'string' ? detail : `Request failed with status ${status}`
}

/** True when the server answered 401: nobody is signed in. */
export function isUnauthorised(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401
}

/** What stopped a request, in words for the page: the server's answer, or no answer at all. */
export function failureReason(error: Error | null): string {
  if (error === null) return 'Something went wrong.'
  return error instanceof ApiError
    ? 'The server answered with an error.'
    : 'The server could not be reached.'
}

type ApiResult<T> = { data?: T; error?: unknown; response: Response }

/** Resolves to the response data, or throws an ApiError for a non-2xx response. */
export async function unwrap<T>(request: Promise<ApiResult<T>>): Promise<T> {
  const { data, error, response } = await request
  if (!response.ok) {
    throw new ApiError(response.status, error)
  }
  return data as T
}

/** The CSRF header that state-changing endpoints require, with this browser's current token. */
export async function csrfHeader() {
  const session = await unwrap(api.GET('/api/session'))
  return { 'X-CSRF-Token': session.csrf_token }
}

export function hasStatus(error: Error | null, status: number): error is ApiError {
  return error instanceof ApiError && error.status === status
}

/** True when the API refused with the given error code. */
export function hasCode(error: Error | null, code: string): error is ApiError {
  return error instanceof ApiError && error.code === code
}

/** What to say when the username asked for belongs to another account. */
export const USERNAME_TAKEN_MESSAGE = 'That username is taken. Choose another.'

const CODE_MESSAGES: Record<string, string> = {
  invalid_credentials: 'The email or password is not right.',
  wrong_current_password: 'Your current password is not right.',
  username_taken: USERNAME_TAKEN_MESSAGE,
  account_exists: 'An account with this email already exists. Sign in instead.',
  email_not_verified: 'Verify your email before you sign in.',
}

const STATUS_MESSAGES: Record<number, string> = {
  400: 'The request could not be understood. Reload the page and try again.',
  401: 'You are signed out. Sign in and try again.',
  403: 'The request was refused. Reload the page and try again.',
  404: 'This could not be found. It may have been deleted.',
  409: 'This clashes with what is already saved. Reload the page and try again.',
  422: 'Some of these details are not valid. Check them and try again.',
  429: 'Too many attempts. Wait a minute, then try again.',
}

/**
 * What to tell the user about a failed request, in fixed words: one for each API error code a
 * form answers to, otherwise one for the status. The server's own sentence is never shown.
 */
export function failureMessage(error: Error): string {
  if (!(error instanceof ApiError)) {
    return 'The request did not reach the server. Check your connection and try again.'
  }
  if (error.code && Object.hasOwn(CODE_MESSAGES, error.code)) return CODE_MESSAGES[error.code]
  if (error.status >= 500) return 'The server had a problem. Try again in a moment.'
  return STATUS_MESSAGES[error.status] ?? 'The request failed. Try again.'
}
