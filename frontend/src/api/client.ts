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
    this.code = (body as { code?: unknown } | undefined)?.code as string | undefined
  }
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
