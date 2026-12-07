import { DeadlineHeader } from './deadline-header'
import { FixturesPanel } from './fixtures-panel'
import { TopPlayersPanel } from './top-players-panel'
import type { UpcomingGameweekQuery } from './use-upcoming-gameweek'

/** Live data for the gameweek with the next deadline: countdown, top players and fixtures. */
export function GameweekSection({ query }: { query: UpcomingGameweekQuery }) {
  return (
    <section
      id="gameweek"
      data-live
      aria-labelledby="gameweek-heading"
      className="scroll-mt-14 bg-background py-24 text-sm leading-normal text-foreground"
    >
      <div className="mx-auto flex w-full max-w-[1200px] flex-col gap-12 px-[clamp(20px,4vw,40px)]">
        <DeadlineHeader query={query} />
        <div className="grid gap-x-6 gap-y-12 min-[1180px]:grid-cols-12">
          <TopPlayersPanel className="min-[1180px]:col-span-7" />
          <FixturesPanel query={query} className="min-[1180px]:col-span-5" />
        </div>
      </div>
    </section>
  )
}
