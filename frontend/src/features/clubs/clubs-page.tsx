import { Link } from 'react-router'

import { failureReason } from '@/api/client'
import type { LeagueTable as LeagueTableData } from '@/api/clubs'
import { PageContainer } from '@/components/app-shell'
import { Tile } from '@/components/bento'
import { LastUpdated } from '@/components/last-updated'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

import { LeagueTable } from './league-table'
import { useLeagueTable } from './use-league-table'

const SKELETON_ROWS = 10

function TableSkeleton() {
  return (
    <Tile role="status" aria-label="Loading the league table" className="flex flex-col gap-2 p-4">
      {Array.from({ length: SKELETON_ROWS }, (_, index) => (
        <Skeleton key={index} className="h-10 rounded-xl" />
      ))}
    </Tile>
  )
}

function PageHeader({ table }: { table?: LeagueTableData }) {
  return (
    <header className="flex flex-col gap-2">
      <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
        League table.{' '}
        {table && table.rows.length > 0 && (
          <span className="text-subtle">After gameweek {table.as_of_gameweek}.</span>
        )}
      </h1>
      {table && <LastUpdated at={table.data_updated_at} />}
    </header>
  )
}

function TableSection({ table }: { table: LeagueTableData }) {
  if (table.rows.length === 0) {
    return (
      <EmptyState
        message="The table appears once the first gameweek has finished."
        action={
          <Button asChild variant="secondary">
            <Link to="/">Go to the home page</Link>
          </Button>
        }
      />
    )
  }

  return (
    <>
      <Tile className="p-4">
        <LeagueTable rows={table.rows} gameweek={table.as_of_gameweek} />
      </Tile>
      <p className="text-xs text-muted-foreground">
        Movement is against the table after the previous gameweek. Form reads oldest to newest.
        xGF and xGA are expected goals for and against, added up from FPL&apos;s player stats.
      </p>
    </>
  )
}

export function ClubsPage() {
  const { data, error, isPending, refetch } = useLeagueTable()

  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <title>League table · FPL Analytics</title>
      <PageHeader table={data} />
      {isPending && <TableSkeleton />}
      {error && !data && (
        <ErrorState
          message={`The league table could not be loaded. ${failureReason(error)}`}
          onRetry={() => void refetch()}
        />
      )}
      {data && <TableSection table={data} />}
    </PageContainer>
  )
}
