import { useRef, useState } from 'react'
import { Link } from 'react-router'

import { failureReason } from '@/api/client'
import type { GameweekFixtures } from '@/api/fixtures'
import type { Plan } from '@/api/plans'
import { PageContainer } from '@/components/app-shell'
import { Tile } from '@/components/bento'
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
import { cn, FOCUS_RING } from '@/lib/utils'

import { PlanComparison } from './plan-comparison'
import { DeletePlanDialog, RenamePlanDialog } from './plan-dialogs'
import { type MenuButton, PlanList } from './plan-list'
import { StartPlan } from './start-plan'
import { MAX_PLANS_PER_GAMEWEEK, type PlansQuery, useImportSquad, usePlans } from './use-plans'

function PlansHeader({ gameweek }: { gameweek: GameweekFixtures }) {
  return (
    <header className="flex flex-col gap-2">
      <p className="text-xs font-medium text-muted-foreground">Plans</p>
      <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
        Gameweek {gameweek.gameweek}.{' '}
        <span className="text-subtle">Deadline {formatDateTime(gameweek.deadline_time)}.</span>
      </h1>
    </header>
  )
}

function PlansSkeleton() {
  return (
    <div role="status" aria-label="Loading your Plans" className="flex flex-col gap-6">
      <Skeleton className="h-16 max-w-xl rounded-2xl" />
      <Skeleton className="h-64 rounded-3xl" />
      <Skeleton className="h-64 rounded-3xl" />
    </div>
  )
}

/** The Plan a dialog is open for, what the dialog does to it, and the menu button that opened it. */
type PlanDialog = { action: 'rename' | 'delete'; plan: Plan; menuButton: MenuButton }

type YourPlansProps = { gameweek: number; plans: Plan[] }

/** The list of Plans with the buttons that start one, and the comparison of the ticked Plans. */
function YourPlans({ gameweek, plans }: YourPlansProps) {
  const headingRef = useRef<HTMLHeadingElement>(null)
  const [uncomparedIds, setUncomparedIds] = useState<number[]>([])
  const [dialog, setDialog] = useState<PlanDialog | null>(null)
  const importSquad = useImportSquad(gameweek)
  const compared = plans.filter((plan) => !uncomparedIds.includes(plan.id))

  /** Returns keyboard focus to the menu button that opened a dialog, or to the heading when its row is gone. */
  function returnFocus(event: Event, menuButton: MenuButton) {
    event.preventDefault()
    const target = menuButton.current ?? headingRef.current
    target?.focus()
  }

  function compare(planId: number, isCompared: boolean) {
    const others = uncomparedIds.filter((id) => id !== planId)
    setUncomparedIds(isCompared ? others : [...others, planId])
  }

  return (
    <>
      <Tile aria-labelledby="plans-heading" className="flex flex-col gap-4 p-4 sm:p-6">
        <div className="flex items-baseline justify-between gap-4">
          <h2
            id="plans-heading"
            ref={headingRef}
            tabIndex={-1}
            className={cn('rounded-sm text-xl font-semibold tracking-[-0.03em]', FOCUS_RING)}
          >
            Your Plans
          </h2>
          <p className="font-mono text-xs text-muted-foreground tabular-nums">
            {plans.length} of {MAX_PLANS_PER_GAMEWEEK}
          </p>
        </div>
        {plans.length === 0 ? (
          <p className="text-muted-foreground">You have no Plan for Gameweek {gameweek} yet.</p>
        ) : (
          <PlanList
            plans={plans}
            uncomparedIds={uncomparedIds}
            onCompare={compare}
            onRename={(plan, menuButton) => setDialog({ action: 'rename', plan, menuButton })}
            onDelete={(plan, menuButton) => setDialog({ action: 'delete', plan, menuButton })}
          />
        )}
        {/* The key clears a failed start when the number of Plans changes. */}
        <StartPlan
          key={plans.length}
          gameweek={gameweek}
          plans={plans}
          importSquad={importSquad}
        />
      </Tile>
      {plans.length > 0 && <PlanComparison plans={compared} importSquad={importSquad} />}
      {dialog?.action === 'rename' && (
        <RenamePlanDialog
          plan={dialog.plan}
          onClose={() => setDialog(null)}
          onCloseAutoFocus={(event) => returnFocus(event, dialog.menuButton)}
        />
      )}
      {dialog?.action === 'delete' && (
        <DeletePlanDialog
          plan={dialog.plan}
          onClose={() => setDialog(null)}
          onCloseAutoFocus={(event) => returnFocus(event, dialog.menuButton)}
        />
      )}
    </>
  )
}

type PlansOrStateProps = { gameweek: UpcomingGameweekQuery; plans: PlansQuery }

/** Exactly one of: the Plans, the end of the season, the error or the loading skeleton. */
function PlansOrState({ gameweek, plans }: PlansOrStateProps) {
  if (gameweek.data && plans.data) {
    return (
      <>
        <PlansHeader gameweek={gameweek.data} />
        <LastUpdated at={plans.data.data_updated_at} />
        <YourPlans gameweek={gameweek.data.gameweek} plans={plans.data.items} />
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
  const failed = gameweek.isError ? gameweek : plans.isError ? plans : null
  if (failed) {
    return (
      <ErrorState
        message={`Your Plans could not be loaded. ${failureReason(failed.error)}`}
        onRetry={() => void failed.refetch()}
        error={failed.error}
      />
    )
  }
  return <PlansSkeleton />
}

/** The signed-in user's Plans for the gameweek with the next deadline: start, open, rename, delete and compare them. */
export function PlansPage() {
  const gameweek = useUpcomingGameweek()
  const plans = usePlans(gameweek.data?.gameweek)

  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <title>Plans · FPL Analytics</title>
      {!(gameweek.data && plans.data) && <h1 className="sr-only">Plans</h1>}
      <PlansOrState gameweek={gameweek} plans={plans} />
    </PageContainer>
  )
}
