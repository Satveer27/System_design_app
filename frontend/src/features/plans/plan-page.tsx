import { ChevronLeft } from 'lucide-react'
import { Link, useParams } from 'react-router'

import { PageContainer } from '@/components/app-shell'
import { TextLink } from '@/components/form'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { hasStatus } from '@/features/auth/validation'
import { formatDateTime } from '@/lib/format'

import { PlanBuilder } from './plan-builder'
import { type OpenPlan, type OpenPlanQuery, useOpenPlan } from './use-open-plan'

const PLANS_PATH = '/plans'
const PLAN_ID_PATTERN = /^[1-9]\d*$/
const MAX_PLAN_ID = 2_147_483_647
const NOT_FOUND_STATUS = 404

/** The Plan ID in the page's address, or null when the address has none the API accepts. */
function usePlanId(): number | null {
  const { planId = '' } = useParams()
  const id = Number(planId)
  return PLAN_ID_PATTERN.test(planId) && id <= MAX_PLAN_ID ? id : null
}

function PlanHeader({ plan, deadline }: Pick<OpenPlan, 'plan' | 'deadline'>) {
  return (
    <header className="flex flex-col items-start gap-2">
      <TextLink to={PLANS_PATH} className="flex items-center gap-1 text-[13px]">
        <ChevronLeft aria-hidden className="size-4" />
        All Plans
      </TextLink>
      <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em] wrap-anywhere">
        {plan.name}.{' '}
        <span className="text-subtle">
          Gameweek {plan.gameweek}, deadline {formatDateTime(deadline)}.
        </span>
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

type PlanOrStateProps = { planId: number | null; openPlan: OpenPlanQuery }

/** Exactly one of: the Plan, the notice that there is none here, the error or the loading skeleton. */
function PlanOrState({ planId, openPlan }: PlanOrStateProps) {
  if (openPlan.data) {
    return (
      <>
        <PlanHeader plan={openPlan.data.plan} deadline={openPlan.data.deadline} />
        <PlanBuilder key={openPlan.data.plan.id} openPlan={openPlan.data} />
      </>
    )
  }
  if (planId === null || hasStatus(openPlan.error, NOT_FOUND_STATUS)) {
    return (
      <EmptyState
        message="You have no Plan at this address."
        action={
          <Button asChild variant="secondary">
            <Link to={PLANS_PATH}>See your Plans</Link>
          </Button>
        }
      />
    )
  }
  if (openPlan.isError) {
    return (
      <ErrorState
        message={`The Plan could not be loaded (${openPlan.error.message}).`}
        onRetry={() => void openPlan.refetch()}
        error={openPlan.error}
      />
    )
  }
  return <PlanSkeleton />
}

/** One of the signed-in user's Plans on the pitch, to edit. */
export function PlanPage() {
  const planId = usePlanId()
  const openPlan = useOpenPlan(planId)

  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <title>{`${openPlan.data?.plan.name ?? 'Plan'} · FPL Analytics`}</title>
      {!openPlan.data && <h1 className="sr-only">Plan</h1>}
      <PlanOrState planId={planId} openPlan={openPlan} />
    </PageContainer>
  )
}
