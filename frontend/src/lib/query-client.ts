import { QueryCache, QueryClient } from '@tanstack/react-query'

import { ApiError } from '@/api/client'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'

const MAX_RETRIES = 2

/** Retries network and server failures; a 4xx answer is final. */
function shouldRetry(failureCount: number, error: Error): boolean {
  const isClientError = error instanceof ApiError && error.status < 500
  return !isClientError && failureCount < MAX_RETRIES
}

/** The app's query client. A read answered 401 reloads the session. */
export const queryClient: QueryClient = new QueryClient({
  queryCache: new QueryCache({ onError: (error) => reloadSessionIfSignedOut(queryClient, error) }),
  defaultOptions: { queries: { retry: shouldRetry } },
})
