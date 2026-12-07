import { useEffect, useRef } from 'react'
import { useSearchParams } from 'react-router'

import { type PlayerFilters, readFilters, writeFilters } from './player-filters'

type UpdateOptions = {
  /** Replaces the current history entry instead of adding one. */
  replace?: boolean
}

/**
 * The view held in the URL's query string, and a function that changes it.
 * A change goes back to the first page unless it sets `page` itself.
 * A change is added to the view written last, which can be newer than `filters`.
 */
export function usePlayerFilters() {
  const [params, setParams] = useSearchParams()
  const filters = readFilters(params)
  const lastWritten = useRef(filters)

  useEffect(() => {
    lastWritten.current = readFilters(params)
  }, [params])

  function update(change: Partial<PlayerFilters>, { replace = false }: UpdateOptions = {}) {
    lastWritten.current = { ...lastWritten.current, page: 1, ...change }
    setParams(writeFilters(lastWritten.current), { replace, preventScrollReset: true })
  }

  return { filters, update }
}

export type UpdatePlayerFilters = ReturnType<typeof usePlayerFilters>['update']
