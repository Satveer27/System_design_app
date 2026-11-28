import { Tile } from '@/components/bento'

import { formatDay, formatTime } from './format'
import type { Fixture } from './sample-data'

export function FixturesTile({ fixtures }: { fixtures: Fixture[] }) {
  const fixturesByDay = Object.entries(
    Object.groupBy(fixtures, (fixture) => formatDay(fixture.kickoff)),
  )

  return (
    <Tile title="Fixtures, in your local time" className="lg:col-span-5">
      <div className="flex flex-col gap-4">
        {fixturesByDay.map(([day, dayFixtures = []]) => (
          <div key={day}>
            <h4 className="mb-2 text-xs font-medium text-muted-foreground">{day}</h4>
            <ul className="flex flex-col gap-2">
              {dayFixtures.map((fixture) => (
                <li key={fixture.home} className="grid grid-cols-[1fr_auto_1fr] items-center gap-2">
                  <span className="text-right">{fixture.home}</span>
                  <time
                    dateTime={fixture.kickoff}
                    className="rounded-md bg-muted px-2 py-1 font-mono text-xs tabular-nums"
                  >
                    {formatTime(fixture.kickoff)}
                  </time>
                  <span>{fixture.away}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </Tile>
  )
}
