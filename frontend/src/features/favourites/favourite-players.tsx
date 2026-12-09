import type { FavouritePlayer } from '@/api/favourites'
import type { PlayerSort } from '@/api/players'
import { SEPARATE_BORDERS } from '@/components/pinned-column'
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
/** The stat with the widest column, for a price of six characters such as £15.8m. */
const WIDEST_STAT: PlayerSort = 'price'

function columnClass(sort: PlayerSort): string {
  return cn(sort === FPL_SORT && 'text-fpl', sort === WIDE_SCREEN_STAT && 'max-sm:hidden')
}

function columnWidth(sort: PlayerSort): string {
  return sort === WIDEST_STAT ? 'w-16' : 'w-11'
}

/**
 * Players with their Favourite star, price, points, form and FPL's expected points, over a key
 * to the shortened headings. Form is left out on phones. The stat columns have fixed widths and
 * the player column takes the rest, so a name that does not fit is cut off.
 */
export function FavouritePlayers({ players }: { players: FavouritePlayer[] }) {
  return (
    <>
      <Table className={cn(SEPARATE_BORDERS, 'table-fixed')}>
        <TableCaption className="sr-only">Your favourite players</TableCaption>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead>Player</TableHead>
            {STAT_COLUMNS.map((column) => (
              <TableHead
                key={column.sort}
                className={cn('text-right', columnWidth(column.sort), columnClass(column.sort))}
              >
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
              <TableCell className="py-1">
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
