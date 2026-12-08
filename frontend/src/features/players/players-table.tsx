import { ArrowDown, ArrowUp } from 'lucide-react'
import type { ReactNode } from 'react'

import type { PlayerSort, PlayerSummary, SortOrder } from '@/api/players'
import {
  PINNED_FIRST_COLUMN,
  PINNED_LAST_COLUMN,
  SEPARATE_BORDERS,
} from '@/components/pinned-column'
import { PlayerPortrait } from '@/components/player-portrait'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { cn, FOCUS_RING } from '@/lib/utils'

import { describeSort, FPL_SORT, PLAYER_COLUMNS, type PlayerColumn } from './player-columns'
import { PlayerIdentity } from './player-identity'

const NUMBER = 'text-right font-mono text-[13px] tabular-nums'

const ORDERS = {
  desc: { ariaSort: 'descending', Arrow: ArrowDown },
  asc: { ariaSort: 'ascending', Arrow: ArrowUp },
} as const

type SortHeaderProps = {
  column: PlayerColumn
  /** The table's order when it is sorted by this column. */
  order?: SortOrder
  onSort: (sort: PlayerSort) => void
}

/** A column header that sorts the table by its stat. The sorted column shows an arrow. */
function SortHeader({ column, order, onSort }: SortHeaderProps) {
  const Arrow = order && ORDERS[order].Arrow
  const isFpl = column.sort === FPL_SORT

  return (
    <TableHead aria-sort={order && ORDERS[order].ariaSort} className={cn('min-w-11', isFpl && 'text-fpl')}>
      <button
        type="button"
        onClick={() => onSort(column.sort)}
        className={cn(
          'relative flex h-7 w-full items-center justify-end gap-1 rounded-sm tracking-[inherit] uppercase transition-colors after:absolute after:-inset-x-2 after:-inset-y-1.5 hover:text-foreground',
          order && !isFpl && 'text-foreground',
          FOCUS_RING,
        )}
      >
        <abbr title={column.full} className="no-underline">
          {column.short}
        </abbr>
        {Arrow && <Arrow aria-hidden className="size-3" />}
      </button>
    </TableHead>
  )
}

/** A last column holding one control per player, under its heading. It stays in view. */
export type RowAction = { heading: string; render: (player: PlayerSummary) => ReactNode }

type PlayerRowProps = {
  player: PlayerSummary
  sort: PlayerSort
  columns: PlayerColumn[]
  rowAction?: RowAction
}

function PlayerRow({ player, sort, columns, rowAction }: PlayerRowProps) {
  return (
    <TableRow className="h-12 hover:bg-transparent">
      <TableCell className={cn(PINNED_FIRST_COLUMN, 'py-1')}>
        <div className="flex items-center gap-3">
          <span className="max-sm:hidden">
            <PlayerPortrait code={player.code} name={player.web_name} position={player.position} />
          </span>
          <div className="min-w-0 max-sm:max-w-32">
            <PlayerIdentity player={player} withPosition />
          </div>
        </div>
      </TableCell>
      {columns.map((column) => (
        <TableCell
          key={column.sort}
          className={cn(
            NUMBER,
            column.sort === sort ? 'font-semibold' : 'text-muted-foreground',
            column.sort === FPL_SORT && 'text-fpl',
          )}
        >
          {column.value(player) ?? <span aria-label="Not available">–</span>}
        </TableCell>
      ))}
      {rowAction && (
        <TableCell className={cn(PINNED_LAST_COLUMN, 'text-right')}>
          {rowAction.render(player)}
        </TableCell>
      )}
    </TableRow>
  )
}

type PlayersTableProps = {
  players: PlayerSummary[]
  sort: PlayerSort
  order: SortOrder
  onSort: (sort: PlayerSort) => void
  /** The stat columns, left to right. Every stat the API can sort by unless given. */
  columns?: PlayerColumn[]
  rowAction?: RowAction
}

/** One page of players with a sortable column per stat. The player column stays in view. */
export function PlayersTable({
  players,
  sort,
  order,
  onSort,
  columns = PLAYER_COLUMNS,
  rowAction,
}: PlayersTableProps) {
  return (
    <Table className={SEPARATE_BORDERS}>
      <TableCaption className="sr-only">Players sorted by: {describeSort(sort, order)}</TableCaption>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead className={cn(PINNED_FIRST_COLUMN, 'w-full')}>Player</TableHead>
          {columns.map((column) => (
            <SortHeader
              key={column.sort}
              column={column}
              order={column.sort === sort ? order : undefined}
              onSort={onSort}
            />
          ))}
          {rowAction && (
            <TableHead className={cn(PINNED_LAST_COLUMN, 'text-right sm:min-w-24')}>
              {rowAction.heading}
            </TableHead>
          )}
        </TableRow>
      </TableHeader>
      <TableBody>
        {players.map((player) => (
          <PlayerRow
            key={player.id}
            player={player}
            sort={sort}
            columns={columns}
            rowAction={rowAction}
          />
        ))}
      </TableBody>
    </Table>
  )
}
