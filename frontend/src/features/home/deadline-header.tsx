import { CircleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

import type { GameweekFixtures } from '@/api/fixtures'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { formatDateTime, plural } from '@/lib/format'

import { type Countdown, countdownTo, twoDigits } from './countdown'
import { useNow } from './use-now'
import { seasonIsOver, type UpcomingGameweekQuery } from './use-upcoming-gameweek'

const CLOCK_HEIGHT = 'h-[calc(clamp(58px,8vw,96px)+1.5rem)]'

function Headline({ lead, follow }: { lead: string; follow?: string }) {
  return (
    <h2
      id="gameweek-heading"
      className="text-[clamp(38px,4.8vw,68px)] leading-[1.02] font-semibold tracking-[-0.05em] text-balance"
    >
      {lead} {follow && <span className="text-subtle">{follow}</span>}
    </h2>
  )
}

function CountdownClock({ countdown, gameweek }: { countdown: Countdown; gameweek: number }) {
  const { days, hours, minutes, seconds } = countdown
  const units = [
    { label: 'Days', value: days },
    { label: 'Hours', value: hours },
    { label: 'Minutes', value: minutes },
    { label: 'Seconds', value: seconds },
  ]
  const timeLeft = `${plural(days, 'day')}, ${plural(hours, 'hour')} and ${plural(minutes, 'minute')}`

  return (
    <div
      role="timer"
      aria-label={`${timeLeft} until the gameweek ${gameweek} deadline`}
      className="flex flex-wrap gap-x-[clamp(12px,3vw,40px)] gap-y-4"
    >
      {units.map((unit) => (
        <div key={unit.label} aria-hidden>
          <div className="font-mono text-[clamp(58px,8vw,96px)] leading-none font-semibold tracking-[-0.05em] tabular-nums">
            {twoDigits(unit.value)}
          </div>
          <div className="mt-2 text-xs font-medium text-muted-foreground">{unit.label}</div>
        </div>
      ))}
    </div>
  )
}

function Note({ children }: { children: ReactNode }) {
  return <p className="text-[15px] text-muted-foreground">{children}</p>
}

function UpcomingDeadline({ upcoming, refetching }: { upcoming: GameweekFixtures; refetching: boolean }) {
  const countdown = countdownTo(upcoming.deadline_time, useNow())

  if (countdown) {
    return (
      <>
        <Headline
          lead={`Gameweek ${upcoming.gameweek}.`}
          follow={`Deadline ${formatDateTime(upcoming.deadline_time)}.`}
        />
        <CountdownClock countdown={countdown} gameweek={upcoming.gameweek} />
      </>
    )
  }
  return (
    <>
      <Headline lead={`Gameweek ${upcoming.gameweek}.`} follow="The deadline has passed." />
      <Note>
        {refetching ? 'Loading the next gameweek.' : 'There are no more deadlines this season.'}
      </Note>
    </>
  )
}

function DeadlineError({ query }: { query: UpcomingGameweekQuery }) {
  return (
    <>
      <Headline lead="The next deadline." follow="Not loaded." />
      <div role="alert" className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <p className="flex items-center gap-2">
          <CircleAlert aria-hidden className="size-4 shrink-0 text-bad" />
          The deadline could not be loaded ({query.error?.message}).
        </p>
        <Button variant="secondary" size="sm" onClick={() => void query.refetch()}>
          Try again
        </Button>
      </div>
    </>
  )
}

/** The next deadline with a countdown, or its loading, error or end-of-season state. */
export function DeadlineHeader({ query }: { query: UpcomingGameweekQuery }) {
  return (
    <header className="flex flex-col gap-6">
      <p className="text-xs font-medium text-muted-foreground">This gameweek</p>
      <DeadlineOrState query={query} />
    </header>
  )
}

function DeadlineOrState({ query }: { query: UpcomingGameweekQuery }) {
  if (query.data) {
    return <UpcomingDeadline upcoming={query.data} refetching={query.isFetching} />
  }
  if (query.isPending) {
    return (
      <>
        <Headline lead="The next deadline." />
        <Skeleton
          role="status"
          aria-label="Loading the deadline"
          className={`${CLOCK_HEIGHT} w-full max-w-md rounded-2xl`}
        />
      </>
    )
  }
  if (seasonIsOver(query)) {
    return <Headline lead="The season is over." follow="No deadlines left." />
  }
  return <DeadlineError query={query} />
}
