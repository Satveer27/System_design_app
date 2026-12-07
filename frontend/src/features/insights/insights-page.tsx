import type { ReactNode } from 'react'

import type { PerformanceInsights, StepUp } from '@/api/insights'
import { PageContainer } from '@/components/app-shell'
import { BentoGrid } from '@/components/bento'
import { LastUpdated } from '@/components/last-updated'
import { Skeleton } from '@/components/ui/skeleton'

import { InsightPanel } from './insight-panel'
import {
  cheapBenchRow,
  injuredRow,
  outOfFormRow,
  performanceRow,
  stepUpRow,
} from './insight-rows'
import { PlayerTable } from './player-table'
import { PERFORMANCE_WINDOW, useOpportunityInsights, usePerformanceInsights } from './use-insights'

const THIRD_WIDTH_FROM_1100 = 'min-[1100px]:col-span-4'

export function InsightsPage() {
  const performance = usePerformanceInsights()
  const opportunities = useOpportunityInsights()
  const updatedAt = (performance.data ?? opportunities.data)?.data_updated_at

  return (
    <PageContainer className="flex flex-col gap-8 py-8">
      <title>Insights · FPL Analytics</title>
      <header className="flex flex-col gap-2">
        <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
          Insights. <span className="text-subtle">Five lists to read before the deadline.</span>
        </h1>
        <UpdateTime at={updatedAt} loading={performance.isPending || opportunities.isPending} />
      </header>

      <BentoGrid>
        <InsightPanel
          title="Over- and under-performing"
          description={`Goals plus assists against expected goals plus assists (xGI), last ${PERFORMANCE_WINDOW} gameweeks.`}
          query={performance}
        >
          {(data) => <PerformanceTables data={data} />}
        </InsightPanel>

        <InsightPanel
          title="Popular but out of form"
          description={`Owned by 10% of managers or more, with the fewest points in the last ${PERFORMANCE_WINDOW} gameweeks.`}
          query={performance}
          className={THIRD_WIDTH_FROM_1100}
        >
          {(data) => (
            <PlayerTable
              label="Popular but out of form"
              valueLabel={`Pts, last ${PERFORMANCE_WINDOW}`}
              rows={data.popular_out_of_form.map(outOfFormRow)}
              emptyMessage="No popular player is out of form right now."
            />
          )}
        </InsightPanel>

        <InsightPanel
          title="Step-ups"
          description="Biggest rise in minutes or points per gameweek over the last 3 gameweeks, against the season average."
          query={opportunities}
          className={THIRD_WIDTH_FROM_1100}
        >
          {(data) => <StepUpTables stepUps={data.step_ups} />}
        </InsightPanel>

        <InsightPanel
          title="Cheap bench"
          description="Most points per £m among players at £5.0m or less."
          query={opportunities}
          className={THIRD_WIDTH_FROM_1100}
        >
          {(data) => (
            <PlayerTable
              label="Cheap bench"
              valueLabel="Pts per £m"
              rows={data.cheap_bench.map(cheapBenchRow)}
              emptyMessage="No player at £5.0m or less has played enough minutes yet."
            />
          )}
        </InsightPanel>

        <InsightPanel
          title="Injured and doubtful"
          description="Every player FPL flags as not fully available, with FPL's news."
          query={opportunities}
        >
          {(data) => (
            <PlayerTable
              label="Injured and doubtful"
              valueLabel="Status"
              rows={data.injured.map(injuredRow)}
              emptyMessage="FPL has no injured or doubtful players listed."
            />
          )}
        </InsightPanel>
      </BentoGrid>
    </PageContainer>
  )
}

type UpdateTimeProps = { at: string | null | undefined; loading: boolean }

/** The update time once either endpoint has answered; until then, a placeholder while a request is still loading. */
function UpdateTime({ at, loading }: UpdateTimeProps) {
  if (at !== undefined) {
    return <LastUpdated at={at} />
  }
  return loading ? <Skeleton aria-hidden className="h-4 w-40" /> : null
}

function SubList({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <h3 className="mb-2 text-xs font-medium text-muted-foreground">{title}</h3>
      {children}
    </div>
  )
}

function PerformanceTables({ data }: { data: PerformanceInsights }) {
  return (
    <div className="grid gap-8 min-[900px]:grid-cols-2">
      <SubList title="Over-performing">
        <PlayerTable
          label="Over-performing"
          valueLabel="G+A vs xGI"
          rows={data.overperforming.map(performanceRow)}
          emptyMessage={`No player has beaten his xGI over the last ${PERFORMANCE_WINDOW} gameweeks.`}
        />
      </SubList>
      <SubList title="Under-performing">
        <PlayerTable
          label="Under-performing"
          valueLabel="G+A vs xGI"
          rows={data.underperforming.map(performanceRow)}
          emptyMessage={`No player has fallen short of his xGI over the last ${PERFORMANCE_WINDOW} gameweeks.`}
        />
      </SubList>
    </div>
  )
}

function StepUpTables({ stepUps }: { stepUps: StepUp[] }) {
  return (
    <div className="grid gap-8">
      <SubList title="Minutes">
        <PlayerTable
          label="Step-ups in minutes"
          valueLabel="Rise per GW"
          rows={stepUps.filter((stepUp) => stepUp.metric === 'minutes').map(stepUpRow)}
          emptyMessage="No player has stepped up in minutes over the last 3 gameweeks."
        />
      </SubList>
      <SubList title="Points">
        <PlayerTable
          label="Step-ups in points"
          valueLabel="Rise per GW"
          rows={stepUps.filter((stepUp) => stepUp.metric === 'points').map(stepUpRow)}
          emptyMessage="No player has stepped up in points over the last 3 gameweeks."
        />
      </SubList>
    </div>
  )
}
