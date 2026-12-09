import type { PlayerMatch } from '@/api/players'
import { Tile } from '@/components/bento'
import { ClubCrest } from '@/components/club-crest'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { venue } from '@/lib/format'
import { cn } from '@/lib/utils'

import { type GameweekRow, isBlank, isDouble } from './gameweek-rows'

export const MATCH_TABLE_ID = 'every-gameweek'

const NUMBER_COLUMNS = ['Min', 'Pts', 'BPS', 'G', 'A', 'xG', 'xA']
const NUMBER_CELL = 'text-right font-mono tabular-nums'

/** Every gameweek of the season, newest first: the numbers behind the chart. */
export function MatchTable({ rows }: { rows: GameweekRow[] }) {
  return (
    <Tile title="Every gameweek" id={MATCH_TABLE_ID} className="scroll-mt-20">
      <Table>
        <TableCaption className="sr-only">Every gameweek of the season, newest first</TableCaption>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead>GW</TableHead>
            <TableHead>Fixture</TableHead>
            {NUMBER_COLUMNS.map((column) => (
              <TableHead key={column} className="text-right">
                {column}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.toReversed().map((row) =>
            isBlank(row) ? (
              <BlankRow key={row.gameweek} gameweek={row.gameweek} />
            ) : (
              row.matches.map((match, index) => (
                <MatchRow key={match.fixture_id} row={row} match={match} isFirst={index === 0} />
              ))
            ),
          )}
        </TableBody>
      </Table>
    </Tile>
  )
}

function BlankRow({ gameweek }: { gameweek: number }) {
  return (
    <TableRow>
      <TableCell className="font-mono">{gameweek}</TableCell>
      <TableCell colSpan={NUMBER_COLUMNS.length + 1} className="text-muted-foreground">
        Blank gameweek, no fixture
      </TableCell>
    </TableRow>
  )
}

type MatchRowProps = { row: GameweekRow; match: PlayerMatch; isFirst: boolean }

function MatchRow({ row, match, isFirst }: MatchRowProps) {
  return (
    <TableRow>
      {isFirst && (
        <TableCell rowSpan={row.matches.length} className="align-top font-mono leading-7">
          {row.gameweek}
          {isDouble(row) && (
            <span className="block font-sans text-xs text-muted-foreground">Double</span>
          )}
        </TableCell>
      )}
      <TableCell>
        <ClubCrest club={match.opponent} /> ({venue(match.was_home)})
      </TableCell>
      <TableCell className={NUMBER_CELL}>{match.minutes}</TableCell>
      <TableCell className={cn(NUMBER_CELL, 'font-medium')}>{match.total_points}</TableCell>
      <TableCell className={NUMBER_CELL}>{match.bps}</TableCell>
      <TableCell className={NUMBER_CELL}>{match.goals}</TableCell>
      <TableCell className={NUMBER_CELL}>{match.assists}</TableCell>
      <TableCell className={NUMBER_CELL}>{match.expected_goals.toFixed(2)}</TableCell>
      <TableCell className={NUMBER_CELL}>{match.expected_assists.toFixed(2)}</TableCell>
    </TableRow>
  )
}
