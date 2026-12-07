import { ChevronLeft, ChevronRight } from 'lucide-react'
import { type ReactNode, useRef } from 'react'

import type { PlayerList, PlayerSort } from '@/api/players'
import { PageContainer } from '@/components/app-shell'
import { Tile } from '@/components/bento'
import { LastUpdated } from '@/components/last-updated'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

import { PlayerFilterBar } from './player-filter-bar'
import { describeSort, FPL_SORT, PLAYER_COLUMNS } from './player-columns'
import { CLEARED_FILTERS, hasActiveFilter, PAGE_SIZE, type PlayerFilters } from './player-filters'
import { PlayersTable } from './players-table'
import { TopPlayers } from './top-players'
import { type UpdatePlayerFilters, usePlayerFilters } from './use-player-filters'
import { type PlayerListQueryResult, usePlayerList } from './use-player-list'

const SKELETON_ROWS = 10
const ABBREVIATED_COLUMNS = PLAYER_COLUMNS.filter((column) => column.short !== column.full)

function pageCount(total: number): number {
  return Math.ceil(total / PAGE_SIZE)
}

function TableSkeleton() {
  return (
    <Tile role="status" aria-label="Loading players" className="flex flex-col gap-2 p-4">
      {Array.from({ length: SKELETON_ROWS }, (_, index) => (
        <Skeleton key={index} className="h-10 rounded-xl" />
      ))}
    </Tile>
  )
}

type PageButtonProps = { disabled: boolean; onClick: () => void; children: ReactNode }

/** A page button that keeps keyboard focus when it reaches the first or last page. */
function PageButton({ disabled, onClick, children }: PageButtonProps) {
  return (
    <Button
      variant="secondary"
      size="sm"
      aria-disabled={disabled}
      className="aria-disabled:opacity-50"
      onClick={() => {
        if (!disabled) {
          onClick()
        }
      }}
    >
      {children}
    </Button>
  )
}

type PageControlsProps = {
  page: number
  total: number
  /** The table's sort in words. */
  sortedBy: string
  onPage: (page: number) => void
}

function PageControls({ page, total, sortedBy, onPage }: PageControlsProps) {
  const pages = pageCount(total)
  const first = (page - 1) * PAGE_SIZE + 1
  const last = Math.min(page * PAGE_SIZE, total)

  return (
    <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
      <p role="status" className="text-xs text-muted-foreground">
        Players {first} to {last} of {total}. Sorted by: {sortedBy}.
      </p>
      {pages > 1 && (
        <nav aria-label="Pages of players" className="flex items-center gap-3">
          <PageButton disabled={page === 1} onClick={() => onPage(page - 1)}>
            <ChevronLeft aria-hidden />
            Previous
          </PageButton>
          <span className="font-mono text-xs text-muted-foreground tabular-nums">
            Page {page} of {pages}
          </span>
          <PageButton disabled={page === pages} onClick={() => onPage(page + 1)}>
            Next
            <ChevronRight aria-hidden />
          </PageButton>
        </nav>
      )}
    </div>
  )
}

type NoPlayersProps = {
  total: number
  filters: PlayerFilters
  update: UpdatePlayerFilters
  onRetry: () => void
}

/** The empty state: a page past the last one, filters that match nobody, or no stored players. */
function NoPlayers({ total, filters, update, onRetry }: NoPlayersProps) {
  if (total > 0) {
    return (
      <EmptyState
        message={`There is no page ${filters.page}. The last one is page ${pageCount(total)}.`}
        action={
          <Button variant="secondary" onClick={() => update({ page: 1 })}>
            Go to the first page
          </Button>
        }
      />
    )
  }
  if (hasActiveFilter(filters)) {
    return (
      <EmptyState
        message="No players match these filters."
        action={
          <Button variant="secondary" onClick={() => update(CLEARED_FILTERS)}>
            Clear filters
          </Button>
        }
      />
    )
  }
  return (
    <EmptyState
      message="No players are stored yet."
      action={
        <Button variant="secondary" onClick={onRetry}>
          Check again
        </Button>
      }
    />
  )
}

/** What each shortened column heading stands for. */
function ColumnKey() {
  return (
    <dl className="flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-muted-foreground">
      {ABBREVIATED_COLUMNS.map((column) => (
        <div key={column.sort} className="flex items-baseline gap-2">
          <dt
            className={cn(
              'font-mono text-[10px] tracking-[0.08em] uppercase',
              column.sort === FPL_SORT ? 'text-fpl' : 'text-foreground',
            )}
          >
            {column.short}
          </dt>
          <dd>{column.full}</dd>
        </div>
      ))}
    </dl>
  )
}

type PlayerListViewProps = {
  list: PlayerList
  filters: PlayerFilters
  stale: boolean
  onSort: (sort: PlayerSort) => void
  onPage: (page: number) => void
}

function PlayerListView({ list, filters, stale, onSort, onPage }: PlayerListViewProps) {
  return (
    <>
      <Tile className={cn('p-4 transition-opacity duration-200', stale && 'opacity-60')}>
        <PlayersTable
          players={list.items}
          sort={filters.sort}
          order={filters.order}
          onSort={onSort}
        />
      </Tile>
      <PageControls
        page={filters.page}
        total={list.total}
        sortedBy={describeSort(filters.sort, filters.order)}
        onPage={onPage}
      />
      <p className="text-xs text-muted-foreground">
        Select a column heading to sort by it, and again to reverse the order.
      </p>
      <ColumnKey />
    </>
  )
}

type ListOrStateProps = {
  query: PlayerListQueryResult
  filters: PlayerFilters
  update: UpdatePlayerFilters
  onPage: (page: number) => void
}

/** Exactly one of: the table, an empty state, the loading skeleton or the error. */
function ListOrState({ query, filters, update, onPage }: ListOrStateProps) {
  function sortBy(sort: PlayerSort) {
    const isReversal = sort === filters.sort && filters.order === 'desc'
    update({ sort, order: isReversal ? 'asc' : 'desc' })
  }

  if (query.data && query.data.items.length > 0) {
    return (
      <PlayerListView
        list={query.data}
        filters={filters}
        stale={query.isPlaceholderData}
        onSort={sortBy}
        onPage={onPage}
      />
    )
  }
  if (query.data) {
    return (
      <NoPlayers
        total={query.data.total}
        filters={filters}
        update={update}
        onRetry={() => void query.refetch()}
      />
    )
  }
  if (query.isPending) {
    return <TableSkeleton />
  }
  return (
    <ErrorState
      message={`Players could not be loaded (${query.error.message}).`}
      onRetry={() => void query.refetch()}
    />
  )
}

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
        <ListOrState query={query} filters={filters} update={update} onPage={goToPage} />
      </section>
    </PageContainer>
  )
}
