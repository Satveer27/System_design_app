import type { LeagueTableRow } from '@/api/clubs'
import { ClubCrest } from '@/components/club-crest'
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
import { FavouriteStar } from '@/features/favourites/favourite-star'
import { cn } from '@/lib/utils'

import { FormGuide } from './form-guide'
import { MovementIndicator } from './movement-indicator'

const SIGNED = new Intl.NumberFormat('en-GB', { signDisplay: 'exceptZero' })

const STAT_COLUMNS = [
  { short: 'P', full: 'Played', value: (row: LeagueTableRow) => row.played },
  { short: 'W', full: 'Won', value: (row: LeagueTableRow) => row.won },
  { short: 'D', full: 'Drawn', value: (row: LeagueTableRow) => row.drawn },
  { short: 'L', full: 'Lost', value: (row: LeagueTableRow) => row.lost },
  { short: 'GF', full: 'Goals for', value: (row: LeagueTableRow) => row.goals_for },
  { short: 'GA', full: 'Goals against', value: (row: LeagueTableRow) => row.goals_against },
  {
    short: 'GD',
    full: 'Goal difference',
    value: (row: LeagueTableRow) => SIGNED.format(row.goal_difference),
  },
]

const XG_COLUMNS = [
  { short: 'xGF', full: 'Expected goals for', value: (row: LeagueTableRow) => row.xg_for },
  { short: 'xGA', full: 'Expected goals against', value: (row: LeagueTableRow) => row.xg_against },
]

const HEAD = 'h-10 font-mono text-[10px] font-normal tracking-[0.08em] text-faint uppercase'
const NUMBER = 'text-right font-mono text-[13px] tabular-nums'
const STICKY_POSITION = cn(PINNED_FIRST_COLUMN, 'w-10 min-w-10')
const STICKY_CLUB = 'sticky left-10 z-10 bg-card'

function Abbr({ short, full }: { short: string; full: string }) {
  return (
    <abbr title={full} className="no-underline">
      {short}
    </abbr>
  )
}

function LeagueTableHeader() {
  return (
    <TableHeader>
      <TableRow className="hover:bg-transparent">
        <TableHead className={cn(HEAD, STICKY_POSITION, 'text-right')}>
          <Abbr short="#" full="Position" />
        </TableHead>
        <TableHead className={cn(HEAD, STICKY_CLUB, 'w-full')}>Club</TableHead>
        <TableHead className={HEAD}>
          <Abbr short="Move" full="Movement since the previous gameweek" />
        </TableHead>
        {STAT_COLUMNS.map((column) => (
          <TableHead key={column.short} className={cn(HEAD, 'text-right')}>
            <Abbr short={column.short} full={column.full} />
          </TableHead>
        ))}
        <TableHead className={cn(HEAD, 'text-right')}>
          <Abbr short="Pts" full="Points" />
        </TableHead>
        <TableHead className={cn(HEAD, 'pl-6')}>Form</TableHead>
        {XG_COLUMNS.map((column) => (
          <TableHead key={column.short} className={cn(HEAD, 'text-right')}>
            <Abbr short={column.short} full={column.full} />
          </TableHead>
        ))}
      </TableRow>
    </TableHeader>
  )
}

function LeagueTableBodyRow({ row }: { row: LeagueTableRow }) {
  return (
    <TableRow className="h-12 hover:bg-transparent">
      <TableCell className={cn(NUMBER, STICKY_POSITION)}>{row.position}</TableCell>
      <TableCell className={cn(STICKY_CLUB, 'py-1')}>
        <div className="flex items-center gap-2 max-sm:gap-1">
          <FavouriteStar
            favourite={{ kind: 'clubs', item: row.club }}
            name={row.club.name}
            className="-ml-1.5"
          />
          <ClubCrest club={row.club} className="gap-2.5 font-medium" crestClassName="size-5" />
          <span className="hidden text-muted-foreground sm:inline">{row.club.name}</span>
        </div>
      </TableCell>
      <TableCell>
        <MovementIndicator movement={row.movement} previousPosition={row.previous_position} />
      </TableCell>
      {STAT_COLUMNS.map((column) => (
        <TableCell key={column.short} className={cn(NUMBER, 'text-muted-foreground')}>
          {column.value(row)}
        </TableCell>
      ))}
      <TableCell className={cn(NUMBER, 'font-semibold')}>{row.points}</TableCell>
      <TableCell className="pl-6">
        <FormGuide form={row.form} />
      </TableCell>
      {XG_COLUMNS.map((column) => (
        <TableCell key={column.short} className={cn(NUMBER, 'text-muted-foreground')}>
          {column.value(row).toFixed(1)}
        </TableCell>
      ))}
    </TableRow>
  )
}

export function LeagueTable({ rows, gameweek }: { rows: LeagueTableRow[]; gameweek: number }) {
  return (
    <Table className={SEPARATE_BORDERS}>
      <TableCaption className="sr-only">
        Premier League table after gameweek {gameweek}
      </TableCaption>
      <LeagueTableHeader />
      <TableBody>
        {rows.map((row) => (
          <LeagueTableBodyRow key={row.club.id} row={row} />
        ))}
      </TableBody>
    </Table>
  )
}
