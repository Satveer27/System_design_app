import { PageContainer } from '@/components/app-shell'
import { Aurora } from '@/components/aurora'
import { BentoGrid, Tile } from '@/components/bento'
import { Button } from '@/components/ui/button'

import { DeadlineTile } from './deadline-tile'
import { FixturesTile } from './fixtures-tile'
import { formatDateTime } from './format'
import { OfferTiles } from './offer-tiles'
import { sampleData } from './sample-data'
import { TopPlayersTile } from './top-players-tile'

export function HomePage() {
  const { gameweek, deadline, updatedAt, topPlayers, fixtures } = sampleData

  return (
    <PageContainer className="flex flex-col gap-8">
      <div className="relative isolate py-12">
        <Aurora />
        <BentoGrid>
          <Tile className="flex flex-col items-start justify-center gap-6 lg:col-span-7 lg:p-12">
            <h1 className="text-5xl leading-tight font-semibold tracking-tight text-balance lg:text-[56px]">
              Make your move before the deadline
            </h1>
            <p className="max-w-md text-base text-muted-foreground">
              A free site for Fantasy Premier League managers to check players and fixtures, plan a
              squad and rank picks. Browsing needs no account.
            </p>
            <Button asChild size="lg">
              <a href="#gameweek">See gameweek {gameweek}</a>
            </Button>
          </Tile>
          <DeadlineTile gameweek={gameweek} deadline={deadline} />
        </BentoGrid>
      </div>

      <section id="gameweek" aria-labelledby="gameweek-heading" className="scroll-mt-8">
        <h2 id="gameweek-heading" className="text-[28px] font-semibold">
          Gameweek {gameweek}
        </h2>
        <p className="mt-1 mb-4 text-muted-foreground">
          Sample data with made-up players and clubs. Last updated{' '}
          <time dateTime={updatedAt}>{formatDateTime(updatedAt)}</time>.
        </p>
        <BentoGrid className="items-start">
          <TopPlayersTile players={topPlayers} />
          <FixturesTile fixtures={fixtures} />
        </BentoGrid>
      </section>

      <section aria-labelledby="offers-heading">
        <h2 id="offers-heading" className="text-[28px] font-semibold">
          What the site offers
        </h2>
        <p className="mt-1 mb-4 text-muted-foreground">
          These are being built. Point predictions, with a public record of their accuracy, come
          later.
        </p>
        <BentoGrid>
          <OfferTiles />
        </BentoGrid>
      </section>
    </PageContainer>
  )
}
