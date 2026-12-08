import { Link } from 'react-router'

import type { GameweekFixtures } from '@/api/fixtures'
import { PageContainer } from '@/components/app-shell'
import { LastUpdated } from '@/components/last-updated'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import {
  seasonIsOver,
  type UpcomingGameweekQuery,
  useUpcomingGameweek,
} from '@/features/home/use-upcoming-gameweek'
import { formatDateTime } from '@/lib/format'

import { PlanBuilder } from './plan-builder'
import { type OpenPlanQuery, useOpenPlan, useStartPlan } from './use-open-plan'

type PlanHeaderProps = {
  gameweek: GameweekFixtures
  /** The Plan's name, or "Plans" before there is one. */
  label: string
}

function PlanHeader({ gameweek, label }: PlanHeaderProps) {
  return (
    <header className="flex flex-col gap-2">
      <p className="text-xs font-medium text-muted-foreground">{label}</p>
      <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
        Gameweek {gameweek.gameweek}.{' '}
        <span className="text-subtle">Deadline {formatDateTime(gameweek.deadline_time)}.</span>
      </h1>
    </header>
  )
}

function PlanSkeleton() {
  return (
    <div role="status" aria-label="Loading the Plan" className="flex flex-col gap-6">
      <Skeleton className="h-16 max-w-xl rounded-2xl" />
      <div className="grid gap-6 min-[900px]:grid-cols-2">
        <Skeleton className="h-[560px] rounded-3xl" />
        <Skeleton className="h-[560px] rounded-3xl" />
      </div>
    </div>
  )
}

/** Says the user has no Plan for the gameweek and starts a blank one. */
function NoPlan({ gameweek }: { gameweek: number }) {
  const start = useStartPlan(gameweek)

  if (start.isError) {
    return (
      <ErrorState
        message={`The Plan could not be started (${start.error.message}).`}
        onRetry={() => start.mutate()}
      />
    )
  }
  return (
    <EmptyState
      message={`You have no Plan for Gameweek ${gameweek} yet.`}
      action={
        <Button variant="secondary" disabled={start.isPending} onClick={() => start.mutate()}>
          {start.isPending ? 'Starting' : 'Start a Plan'}
        </Button>
      }
    />
  )
}

type PlanOrStateProps = { gameweek: UpcomingGameweekQuery; openPlan: OpenPlanQuery }

/** Exactly one of: the Plan, the offer to start one, the end of the season, the loading skeleton or the error. */
function PlanOrState({ gameweek, openPlan }: PlanOrStateProps) {
  if (gameweek.data && openPlan.data) {
    return (
      <>
        <PlanHeader gameweek={gameweek.data} label={openPlan.data.plan.name} />
        <PlanBuilder key={openPlan.data.plan.id} openPlan={openPlan.data} />
      </>
    )
  }
  if (gameweek.data && openPlan.data === null) {
    return (
      <>
        <PlanHeader gameweek={gameweek.data} label="Plans" />
        <LastUpdated at={gameweek.data.data_updated_at} />
        <NoPlan gameweek={gameweek.data.gameweek} />
      </>
    )
  }
  if (seasonIsOver(gameweek)) {
    return (
      <EmptyState
        message="The season is over, so there is no gameweek to plan for."
        action={
          <Button asChild variant="secondary">
            <Link to="/players">Browse players</Link>
          </Button>
        }
      />
    )
  }
  const failed = gameweek.isError ? gameweek : openPlan.isError ? openPlan : null
  if (failed) {
    return (
      <ErrorState
        message={`The Plan could not be loaded (${failed.error.message}).`}
        onRetry={() => void failed.refetch()}
      />
    )
  }
  return <PlanSkeleton />
}

/** The signed-in user's first Plan for the gameweek with the next deadline, to add players to and remove them from. */
export function PlansPage() {
  const gameweek = useUpcomingGameweek()
  const openPlan = useOpenPlan(gameweek.data?.gameweek)

  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <title>Plans · FPL Analytics</title>
      <PlanOrState gameweek={gameweek} openPlan={openPlan} />
    </PageContainer>
  )
}
