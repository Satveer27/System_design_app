import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router'

import { failureReason } from '@/api/client'
import type { GameweekFixture, GameweekFixtures } from '@/api/fixtures'
import { Tile } from '@/components/bento'
import { ClubCrest } from '@/components/club-crest'
import { LastUpdated } from '@/components/last-updated'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { formatDay, formatTime } from '@/lib/format'
import { cn } from '@/lib/utils'

import { seasonIsOver, type UpcomingGameweekQuery } from './use-upcoming-gameweek'

type FixtureDay = { day: string; fixtures: GameweekFixture[] }

const UNSCHEDULED = 'Date to be confirmed'

/** Groups fixtures that kick off on the same day, in the order given. */
function byDay(fixtures: GameweekFixture[]): FixtureDay[] {
  const days: FixtureDay[] = []
  for (const fixture of fixtures) {
    const day = fixture.kickoff_time ? formatDay(fixture.kickoff_time) : UNSCHEDULED
    const last = days.at(-1)
    if (last?.day === day) {
      last.fixtures.push(fixture)
    } else {
      days.push({ day, fixtures: [fixture] })
    }
  }
  return days
}

/** "Full time", "Live", the kickoff time, or a dash for a fixture with no date. */
function fixtureState(fixture: GameweekFixture): string {
  if (fixture.finished) return 'Full time'
  if (fixture.started) return 'Live'
  return fixture.kickoff_time ? formatTime(fixture.kickoff_time) : '–'
}

function FixtureRow({ fixture }: { fixture: GameweekFixture }) {
  const hasScore = fixture.home_score !== null && fixture.away_score !== null

  return (
    <li className="grid h-11 grid-cols-[4.5rem_4.25rem_3.5rem_4.25rem] items-center border-b border-divider last:border-0">
      <span className="font-mono text-xs text-muted-foreground tabular-nums">
        {fixtureState(fixture)}
      </span>
      <ClubCrest
        club={fixture.home}
        className="flex-row-reverse justify-self-end gap-2 font-medium"
        crestClassName="size-5"
      />
      <span className="text-center font-mono text-[13px] text-muted-foreground tabular-nums">
        {hasScore ? `${fixture.home_score} – ${fixture.away_score}` : 'v'}
      </span>
      <ClubCrest club={fixture.away} className="gap-2 font-medium" crestClassName="size-5" />
    </li>
  )
}

function FixtureList({ upcoming }: { upcoming: GameweekFixtures }) {
  return (
    <>
      <Tile aria-label={`Gameweek ${upcoming.gameweek} fixtures`} className="flex flex-col gap-4 p-4 sm:p-6">
        {byDay(upcoming.fixtures).map((group) => (
          <div key={group.day}>
            <h4 className="font-mono text-[10px] tracking-[0.08em] text-faint uppercase">
              {group.day}
            </h4>
            <ul>
              {group.fixtures.map((fixture) => (
                <FixtureRow key={fixture.id} fixture={fixture} />
              ))}
            </ul>
          </div>
        ))}
      </Tile>
      <div className="flex flex-wrap justify-between gap-x-6 gap-y-1">
        <p className="text-xs text-muted-foreground">Kickoff times are in your time zone.</p>
        <LastUpdated at={upcoming.data_updated_at} />
      </div>
    </>
  )
}

function FixtureDifficultyButton() {
  return (
    <Button asChild variant="secondary">
      <Link to="/fixtures">See fixture difficulty</Link>
    </Button>
  )
}

/** Exactly one of: the fixtures, an empty state, the loading skeleton or the error. */
function FixturesOrState({ query }: { query: UpcomingGameweekQuery }) {
  if (query.data && query.data.fixtures.length > 0) {
    return <FixtureList upcoming={query.data} />
  }
  if (query.data) {
    return (
      <EmptyState
        message={`Gameweek ${query.data.gameweek} has no fixtures yet.`}
        action={<FixtureDifficultyButton />}
      />
    )
  }
  if (query.isPending) {
    return <Skeleton role="status" aria-label="Loading fixtures" className="h-[620px] rounded-3xl" />
  }
  if (seasonIsOver(query)) {
    return (
      <EmptyState
        message="There are no gameweeks left this season."
        action={
          <Button asChild variant="secondary">
            <Link to="/clubs">See the league table</Link>
          </Button>
        }
      />
    )
  }
  return (
    <ErrorState
      message={`Fixtures could not be loaded. ${failureReason(query.error)}`}
      onRetry={() => void query.refetch()}
    />
  )
}

type FixturesPanelProps = { query: UpcomingGameweekQuery; className?: string }

/** The fixtures of the gameweek with the next deadline. */
export function FixturesPanel({ query, className }: FixturesPanelProps) {
  return (
    <section aria-labelledby="fixtures-heading" className={cn('flex flex-col gap-4', className)}>
      <div className="flex min-h-8 flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <h3 id="fixtures-heading" className="text-xl font-semibold tracking-[-0.03em]">
          {query.data ? `Gameweek ${query.data.gameweek} fixtures` : 'Fixtures'}
        </h3>
        <Link
          to="/fixtures"
          className="inline-flex items-center gap-1 text-[13px] font-medium text-link underline-offset-4 hover:underline"
        >
          Fixture difficulty
          <ChevronRight aria-hidden className="size-4" />
        </Link>
      </div>
      <FixturesOrState query={query} />
    </section>
  )
}
