import { Link, useParams } from 'react-router'

import type { PlayerDetail } from '@/api/players'
import { ApiError } from '@/api/client'
import { PageContainer } from '@/components/app-shell'
import { BentoGrid } from '@/components/bento'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

import { BestWorstPanel } from './best-worst-panel'
import { gameweekRows } from './gameweek-rows'
import { MatchTable } from './match-table'
import { PlayerHeader } from './player-header'
import { PointsPanel } from './points-panel'
import { RightNowPanel, SeasonPanel } from './season-panels'
import { UpcomingPanel } from './upcoming-panel'
import { usePlayer } from './use-player'

const PLAYER_ID_PATTERN = /^[1-9]\d*$/
const MAX_PLAYER_ID = 2_147_483_647

/** The player ID in the page's address, or null when the address has none the API accepts. */
function usePlayerId(): number | null {
  const { playerId = '' } = useParams()
  const id = Number(playerId)
  return PLAYER_ID_PATTERN.test(playerId) && id <= MAX_PLAYER_ID ? id : null
}

export function PlayerPage() {
  const playerId = usePlayerId()

  return (
    <PageContainer className="py-8">
      {playerId === null ? <PlayerNotFound /> : <PlayerView playerId={playerId} />}
    </PageContainer>
  )
}

/** The title and heading of a page that has no player to show. */
function NoPlayerHeading() {
  return (
    <>
      <title>Player · FPL Analytics</title>
      <h1 className="sr-only">Player</h1>
    </>
  )
}

function PlayerView({ playerId }: { playerId: number }) {
  const query = usePlayer(playerId)

  if (query.isPending) {
    return (
      <>
        <NoPlayerHeading />
        <PlayerSkeleton />
      </>
    )
  }
  if (query.isError) {
    if (query.error instanceof ApiError && query.error.status === 404) {
      return <PlayerNotFound />
    }
    return (
      <>
        <NoPlayerHeading />
        <ErrorState message="This player failed to load." onRetry={() => query.refetch()} />
      </>
    )
  }
  return <PlayerContent player={query.data} />
}

function PlayerContent({ player }: { player: PlayerDetail }) {
  const rows = gameweekRows(player)

  return (
    <div className="flex flex-col gap-8">
      <title>{`${player.web_name} · FPL Analytics`}</title>
      <PlayerHeader player={player} />
      <BentoGrid>
        <SeasonPanel player={player} />
        <RightNowPanel player={player} />
        <PointsPanel rows={rows} />
        <BestWorstPanel player={player} />
        <UpcomingPanel upcoming={player.upcoming} />
        {rows.length > 0 && <MatchTable rows={rows} />}
      </BentoGrid>
    </div>
  )
}

function PlayerNotFound() {
  return (
    <>
      <NoPlayerHeading />
      <EmptyState
        message="There is no player at this address."
        action={
          <Button asChild>
            <Link to="/">Go to the home page</Link>
          </Button>
        }
      />
    </>
  )
}

function PlayerSkeleton() {
  return (
    <div role="status" aria-label="Loading player" className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Skeleton className="h-4 w-20" />
        <Skeleton className="h-10 w-full max-w-xl rounded-xl" />
        <Skeleton className="h-4 w-40" />
      </div>
      <BentoGrid>
        <Skeleton className="col-span-12 h-60 rounded-3xl min-[900px]:col-span-8" />
        <Skeleton className="col-span-12 h-60 rounded-3xl min-[900px]:col-span-4" />
        <Skeleton className="col-span-12 h-96 rounded-3xl" />
      </BentoGrid>
    </div>
  )
}
