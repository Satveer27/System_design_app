import { usePlayerFilters } from './use-player-filters'
import { usePlayerList } from './use-player-list'

export const SEARCH_PAGE_SIZE = 10

/** The player filters in the URL and the page of players they select, ten a page. */
export function usePlayerSearch() {
  const { filters, update } = usePlayerFilters()
  return { filters, update, query: usePlayerList(filters, SEARCH_PAGE_SIZE) }
}

export type PlayerSearchQuery = ReturnType<typeof usePlayerSearch>
