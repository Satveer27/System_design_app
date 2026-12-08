import type { LucideIcon } from 'lucide-react'
import { type ReactNode, useRef } from 'react'

import { Button } from '@/components/ui/button'

import { PLAYER_COLUMNS } from './player-columns'
import { PlayerFilterBar } from './player-filter-bar'
import { PlayerList } from './player-list'
import type { RowAction } from './players-table'
import { type PlayerSearchQuery, SEARCH_PAGE_SIZE } from './use-player-search'

const SHOWN_STATS = ['price', 'fpl_expected_points_next', 'total_points']
const COLUMNS = SHOWN_STATS.flatMap((sort) =>
  PLAYER_COLUMNS.filter((column) => column.sort === sort),
)

type RowActionButtonProps = {
  icon: LucideIcon
  word: string
  /** What the button does, naming the player. */
  label: string
  onClick: () => void
}

/** A row's control. Under 640px it shows its icon only, and takes touches 8px past each edge. */
export function RowActionButton({ icon: Icon, word, label, onClick }: RowActionButtonProps) {
  return (
    <Button
      variant="secondary"
      size="sm"
      aria-label={label}
      className="relative max-sm:after:absolute max-sm:after:-inset-2"
      onClick={onClick}
    >
      <Icon aria-hidden />
      <span className="max-sm:hidden">{word}</span>
    </Button>
  )
}

/** The words a row shows when it has no control. */
export function RowActionNote({ children }: { children: string }) {
  return (
    <span className="inline-block text-xs leading-tight text-muted-foreground max-sm:w-9 max-sm:whitespace-normal">
      {children}
    </span>
  )
}

type PlayerSearchProps = {
  search: PlayerSearchQuery
  /** What adding a player does. */
  hint: string
  rowAction: RowAction
  /** Controls between the hint and the filters. */
  children?: ReactNode
}

/** The player table's filters over a short table, with a control per player. */
export function PlayerSearch({ search, hint, rowAction, children }: PlayerSearchProps) {
  const { filters, update, query } = search
  const sectionRef = useRef<HTMLElement>(null)

  function goToPage(page: number) {
    update({ page })
    sectionRef.current?.scrollIntoView()
  }

  return (
    <section
      ref={sectionRef}
      aria-labelledby="add-players-heading"
      className="flex min-w-0 scroll-mt-20 flex-col gap-4"
    >
      <div className="flex flex-col gap-1">
        <h2 id="add-players-heading" className="text-xl font-semibold tracking-[-0.03em]">
          Add players
        </h2>
        <p className="min-h-8 text-xs text-muted-foreground">{hint}</p>
      </div>
      {children}
      <PlayerFilterBar filters={filters} update={update} />
      <PlayerList
        query={query}
        filters={filters}
        update={update}
        onPage={goToPage}
        pageSize={SEARCH_PAGE_SIZE}
        columns={COLUMNS}
        rowAction={rowAction}
      />
    </section>
  )
}
