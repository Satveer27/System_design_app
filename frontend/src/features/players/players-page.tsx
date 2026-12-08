import { useRef } from 'react'

import { PageContainer } from '@/components/app-shell'
import { LastUpdated } from '@/components/last-updated'

import { PlayerFilterBar } from './player-filter-bar'
import { PlayerList } from './player-list'
import { TopPlayers } from './top-players'
import { usePlayerFilters } from './use-player-filters'
import { usePlayerList } from './use-player-list'

/** Every player in a table that filters, sorts and pages through the URL, under the top five per position. */
export function PlayersPage() {
  const { filters, update } = usePlayerFilters()
  const query = usePlayerList(filters)
  const listRef = useRef<HTMLElement>(null)

  function goToPage(page: number) {
    update({ page })
    listRef.current?.scrollIntoView()
  }

  return (
    <PageContainer className="flex flex-col gap-8 py-8">
      <title>Players · FPL Analytics</title>
      <header className="flex flex-col gap-2">
        <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
          Players. <span className="text-subtle">Filter, sort and share the view.</span>
        </h1>
        <div className="min-h-4">
          {query.data && <LastUpdated at={query.data.data_updated_at} />}
        </div>
      </header>

      <TopPlayers
        by={filters.topBy}
        onByChange={(topBy) => update({ topBy, page: filters.page })}
      />

      <section
        ref={listRef}
        aria-labelledby="all-players-heading"
        className="flex scroll-mt-20 flex-col gap-4"
      >
        <h2 id="all-players-heading" className="text-xl font-semibold tracking-[-0.03em]">
          All players
        </h2>
        <PlayerFilterBar filters={filters} update={update} />
        <PlayerList
          query={query}
          filters={filters}
          update={update}
          onPage={goToPage}
          withFavouriteStar
        />
      </section>
    </PageContainer>
  )
}
