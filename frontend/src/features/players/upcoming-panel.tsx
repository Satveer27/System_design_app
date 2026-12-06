import type { UpcomingFixture } from '@/api/players'
import { Tile } from '@/components/bento'
import { BlankChip, FixtureChip } from '@/components/fixture-chip'
import { formatDateTime } from '@/lib/format'

type UpcomingGameweek = { gameweek: number; fixtures: UpcomingFixture[] }

export function UpcomingPanel({ upcoming }: { upcoming: UpcomingFixture[] }) {
  return (
    <Tile title="Next fixtures" className="min-[900px]:col-span-7">
      {upcoming.length === 0 ? (
        <p className="text-muted-foreground">No fixtures left this season.</p>
      ) : (
        <ol className="divide-y divide-divider">
          {byGameweek(upcoming).map((entry) => (
            <UpcomingRow key={entry.gameweek} entry={entry} />
          ))}
        </ol>
      )}
    </Tile>
  )
}

function UpcomingRow({ entry }: { entry: UpcomingGameweek }) {
  const isBlank = entry.fixtures[0].opponent === null
  const isDouble = entry.fixtures.length > 1

  return (
    <li className="grid grid-cols-[4.5rem_1fr] items-start gap-3 py-3 first:pt-0 last:pb-0">
      <div>
        <div className="font-mono text-xs">GW{entry.gameweek}</div>
        {(isBlank || isDouble) && (
          <div className="text-xs text-muted-foreground">{isBlank ? 'Blank' : 'Double'}</div>
        )}
      </div>
      <ul className="grid gap-2">
        {isBlank ? (
          <li>
            <BlankChip />
          </li>
        ) : (
          entry.fixtures.map((fixture) => (
            <UpcomingFixtureLine key={fixture.opponent?.id} fixture={fixture} />
          ))
        )}
      </ul>
    </li>
  )
}

function UpcomingFixtureLine({ fixture }: { fixture: UpcomingFixture }) {
  const { opponent, was_home: wasHome, difficulty, kickoff_time: kickoff } = fixture
  if (opponent === null || wasHome === null || difficulty === null) {
    return null
  }

  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <FixtureChip opponent={opponent.short_name} wasHome={wasHome} difficulty={difficulty} />
      <span className="font-mono text-xs text-muted-foreground tabular-nums">
        {kickoff ? formatDateTime(kickoff) : 'Date to be confirmed'}
      </span>
      <span aria-hidden className="ml-auto text-xs text-muted-foreground">
        Difficulty {difficulty}
      </span>
    </li>
  )
}

function byGameweek(upcoming: UpcomingFixture[]): UpcomingGameweek[] {
  const groups: UpcomingGameweek[] = []
  for (const fixture of upcoming) {
    const last = groups.at(-1)
    if (last?.gameweek === fixture.gameweek) {
      last.fixtures.push(fixture)
    } else {
      groups.push({ gameweek: fixture.gameweek, fixtures: [fixture] })
    }
  }
  return groups
}
