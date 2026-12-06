import { QueryClient } from '@tanstack/react-query'

import { ApiError } from '@/api/client'

const MAX_RETRIES = 2

/** Retries network and server failures; a 4xx answer is final. */
function shouldRetry(failureCount: number, error: Error): boolean {
  const isClientError = error instanceof ApiError && error.status < 500
  return !isClientError && failureCount < MAX_RETRIES
}

export const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: shouldRetry } },
})
