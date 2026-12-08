import { ChevronLeft, ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'

import type { PlayerList as PlayerListPage, PlayerSort } from '@/api/players'
import { Tile } from '@/components/bento'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

import { describeSort, FPL_SORT, PLAYER_COLUMNS, type PlayerColumn } from './player-columns'
import { CLEARED_FILTERS, hasActiveFilter, PAGE_SIZE, type PlayerFilters } from './player-filters'
import { PlayersTable, type RowAction } from './players-table'
import type { UpdatePlayerFilters } from './use-player-filters'
import type { PlayerListQueryResult } from './use-player-list'

const SKELETON_ROWS = 10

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
  pageSize: number
  total: number
  /** The table's sort in words. */
  sortedBy: string
  onPage: (page: number) => void
}

function PageControls({ page, pageSize, total, sortedBy, onPage }: PageControlsProps) {
  const pages = Math.ceil(total / pageSize)
  const first = (page - 1) * pageSize + 1
  const last = Math.min(page * pageSize, total)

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
  pageSize: number
  filters: PlayerFilters
  update: UpdatePlayerFilters
  onRetry: () => void
}

/** The empty state: a page past the last one, filters that match nobody, or no stored players. */
function NoPlayers({ total, pageSize, filters, update, onRetry }: NoPlayersProps) {
  if (total > 0) {
    return (
      <EmptyState
        message={`There is no page ${filters.page}. The last one is page ${Math.ceil(total / pageSize)}.`}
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
function ColumnKey({ columns }: { columns: PlayerColumn[] }) {
  return (
    <dl className="flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-muted-foreground">
      {columns
        .filter((column) => column.short !== column.full)
        .map((column) => (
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
  list: PlayerListPage
  filters: PlayerFilters
  stale: boolean
  pageSize: number
  columns: PlayerColumn[]
  rowAction?: RowAction
  onSort: (sort: PlayerSort) => void
  onPage: (page: number) => void
}

function PlayerListView({
  list,
  filters,
  stale,
  pageSize,
  columns,
  rowAction,
  onSort,
  onPage,
}: PlayerListViewProps) {
  return (
    <>
      <Tile className={cn('p-4 transition-opacity duration-200', stale && 'opacity-60')}>
        <PlayersTable
          players={list.items}
          sort={filters.sort}
          order={filters.order}
          columns={columns}
          rowAction={rowAction}
          onSort={onSort}
        />
      </Tile>
      <PageControls
        page={filters.page}
        pageSize={pageSize}
        total={list.total}
        sortedBy={describeSort(filters.sort, filters.order)}
        onPage={onPage}
      />
      <p className="text-xs text-muted-foreground">
        Select a column heading to sort by it, and again to reverse the order.
      </p>
      <ColumnKey columns={columns} />
    </>
  )
}

type PlayerListProps = {
  query: PlayerListQueryResult
  filters: PlayerFilters
  update: UpdatePlayerFilters
  onPage: (page: number) => void
  /** Players per page, as the query asked for. 50 unless given. */
  pageSize?: number
  /** The stat columns, left to right. Every column unless given. */
  columns?: PlayerColumn[]
  rowAction?: RowAction
}

/** Exactly one of: the table with its page controls, an empty state, the loading skeleton or the error. */
export function PlayerList({
  query,
  filters,
  update,
  onPage,
  pageSize = PAGE_SIZE,
  columns = PLAYER_COLUMNS,
  rowAction,
}: PlayerListProps) {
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
        pageSize={pageSize}
        columns={columns}
        rowAction={rowAction}
        onSort={sortBy}
        onPage={onPage}
      />
    )
  }
  if (query.data) {
    return (
      <NoPlayers
        total={query.data.total}
        pageSize={pageSize}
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
