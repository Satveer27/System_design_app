import { useSearchParams } from 'react-router'

import { type PlayerFilters, readFilters, writeFilters } from './player-filters'

type UpdateOptions = {
  /** Replaces the current history entry instead of adding one. */
  replace?: boolean
}

/**
 * The view held in the URL's query string, and a function that changes it.
 * A change goes back to the first page unless it sets `page` itself.
 */
export function usePlayerFilters() {
  const [params, setParams] = useSearchParams()
  const filters = readFilters(params)

  function update(change: Partial<PlayerFilters>, { replace = false }: UpdateOptions = {}) {
    setParams(writeFilters({ ...filters, page: 1, ...change }), {
      replace,
      preventScrollReset: true,
    })
  }

  return { filters, update }
}

export type UpdatePlayerFilters = ReturnType<typeof usePlayerFilters>['update']
