import type { ClubDifficulty, DifficultyCell, DifficultyFixture } from '@/api/fixtures'
import { ClubCrest } from '@/components/club-crest'
import { DIFFICULTY_STYLES, difficultySurface } from '@/components/fixture-chip'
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

import { runEase } from './fixture-run'

/**
 * One block per fixture. On phones the crest, the opponent and the difficulty are stacked; from
 * 640px the opponent is on the left and the difficulty on the right.
 */
const BLOCK =
  'flex h-13 flex-col items-center justify-center rounded-md font-mono text-[10px] sm:h-10 sm:flex-row sm:justify-between sm:px-3 sm:text-xs'

function FixtureBlock({ fixture }: { fixture: DifficultyFixture }) {
  return (
    <div className={cn(BLOCK, DIFFICULTY_STYLES[fixture.difficulty])}>
      <span className="flex items-center gap-x-1.5 max-sm:flex-wrap max-sm:justify-center">
        <ClubCrest
          club={fixture.opponent}
          surface={difficultySurface(fixture.difficulty)}
          className="max-sm:contents"
          crestClassName="max-sm:h-3.5 max-sm:w-full"
        />
        <span>{venue(fixture.was_home)}</span>
      </span>
      <span className="text-xs font-semibold tabular-nums sm:text-[13px]">
        <span className="sr-only">, difficulty </span>
        {fixture.difficulty}
        <span className="sr-only"> of 5</span>
      </span>
    </div>
  )
}

function BlankBlock() {
  return (
    <div className={cn(BLOCK, 'border border-dashed text-muted-foreground sm:justify-center')}>
      Blank<span className="sr-only"> gameweek, no fixture</span>
    </div>
  )
}

function GameweekCell({ cell }: { cell: DifficultyCell }) {
  if (cell.fixtures.length === 0) {
    return <BlankBlock />
  }

  return (
    <div className="flex flex-col gap-0.5">
      {cell.fixtures.length > 1 && <span className="sr-only">Double gameweek: </span>}
      {cell.fixtures.map((fixture) => (
        <FixtureBlock key={`${fixture.opponent.id}-${fixture.was_home}`} fixture={fixture} />
      ))}
    </div>
  )
}

function ClubRow({ club }: { club: ClubDifficulty }) {
  return (
    <TableRow className="hover:bg-transparent">
      <th scope="row" className="text-left font-medium">
        <ClubCrest
          club={club.club}
          className="max-sm:flex-col max-sm:gap-0.5 max-sm:leading-none"
          crestClassName="max-sm:size-3.5"
        />
      </th>
      {club.cells.map((cell) => (
        <TableCell key={cell.gameweek} className="h-auto p-0">
          <GameweekCell cell={cell} />
        </TableCell>
      ))}
      <TableCell className="h-auto p-0 text-right font-mono text-[13px] font-semibold tabular-nums">
        {runEase(club)}
      </TableCell>
    </TableRow>
  )
}

type DifficultyGridProps = { gameweeks: number[]; clubs: ClubDifficulty[] }

/** Each club's fixtures per gameweek, coloured and numbered by FPL's difficulty rating. */
export function DifficultyGrid({ gameweeks, clubs }: DifficultyGridProps) {
  return (
    <Table className="table-fixed border-separate border-spacing-0.5 sm:border-spacing-1">
      <TableCaption className="sr-only">
        Fixture difficulty by club, gameweeks {gameweeks[0]} to {gameweeks.at(-1)}
      </TableCaption>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead className="h-8 w-9 px-0 sm:w-14">Club</TableHead>
          {gameweeks.map((gameweek) => (
            <TableHead key={gameweek} className="h-8 px-0 text-center">
              <abbr title={`Gameweek ${gameweek}`} className="no-underline">
                GW{gameweek}
              </abbr>
            </TableHead>
          ))}
          <TableHead className="h-8 w-9 px-0 text-right sm:w-12">
            <abbr title="Ease of the run: higher is easier" className="no-underline">
              Ease
            </abbr>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody className="animate-in duration-200 fade-in motion-reduce:animate-none">
        {clubs.map((club) => (
          <ClubRow key={club.club.id} club={club} />
        ))}
      </TableBody>
    </Table>
  )
}
