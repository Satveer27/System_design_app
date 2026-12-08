import type { FavouritePlayer } from '@/api/favourites'
import type { PlayerSort } from '@/api/players'
import { PINNED_FIRST_COLUMN, SEPARATE_BORDERS } from '@/components/pinned-column'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { ColumnKey } from '@/features/players/column-key'
import { PlayerCell } from '@/features/players/player-cell'
import { FPL_SORT, PLAYER_COLUMNS } from '@/features/players/player-columns'
import { cn } from '@/lib/utils'

const SHOWN_STATS: PlayerSort[] = ['price', 'total_points', 'form', FPL_SORT]
const STAT_COLUMNS = PLAYER_COLUMNS.filter((column) => SHOWN_STATS.includes(column.sort))
/** The stat hidden below the `sm` breakpoint. */
const WIDE_SCREEN_STAT: PlayerSort = 'form'

function columnClass(sort: PlayerSort): string {
  return cn(sort === FPL_SORT && 'text-fpl', sort === WIDE_SCREEN_STAT && 'max-sm:hidden')
}

/**
 * Players with their Favourite star, price, points, form and FPL's expected points, over a key
 * to the shortened headings. Form is left out on phones.
 */
export function FavouritePlayers({ players }: { players: FavouritePlayer[] }) {
  return (
    <>
      <Table className={SEPARATE_BORDERS}>
        <TableCaption className="sr-only">Your favourite players</TableCaption>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className={cn(PINNED_FIRST_COLUMN, 'w-full')}>Player</TableHead>
            {STAT_COLUMNS.map((column) => (
              <TableHead key={column.sort} className={cn('min-w-11 text-right', columnClass(column.sort))}>
                <abbr title={column.full} className="no-underline">
                  {column.short}
                </abbr>
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {players.map((player) => (
            <TableRow key={player.id} className="h-12 hover:bg-transparent">
              <TableCell className={cn(PINNED_FIRST_COLUMN, 'py-1')}>
                <PlayerCell player={player} withFavouriteStar />
              </TableCell>
              {STAT_COLUMNS.map((column) => (
                <TableCell
                  key={column.sort}
                  className={cn(
                    'text-right font-mono text-[13px] text-muted-foreground tabular-nums',
                    columnClass(column.sort),
                  )}
                >
                  {column.value(player) ?? <span aria-label="Not available">–</span>}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <div className="mt-4 px-2">
        <ColumnKey columns={STAT_COLUMNS} />
      </div>
    </>
  )
}
