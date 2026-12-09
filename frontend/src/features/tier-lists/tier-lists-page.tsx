import { failureReason } from '@/api/client'
import { PageContainer } from '@/components/app-shell'
import { LastUpdated } from '@/components/last-updated'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { usePlayerSearch } from '@/features/players/use-player-search'

import { TierListBuilder } from './tier-list-builder'
import { useOpenTierList, useStartTierList } from './use-open-tier-list'

function TierListSkeleton() {
  return (
    <div role="status" aria-label="Loading the Tier List" className="flex flex-col gap-6">
      <Skeleton className="h-16 max-w-md rounded-2xl" />
      <div className="grid gap-6 min-[900px]:grid-cols-2">
        <Skeleton className="h-[560px] rounded-3xl" />
        <Skeleton className="h-[560px] rounded-3xl" />
      </div>
    </div>
  )
}

/** Says the user has no Tier List and starts one with five empty tiers. */
function NoTierList() {
  const start = useStartTierList()

  if (start.isError) {
    return (
      <ErrorState
        message={`The Tier List could not be started. ${failureReason(start.error)}`}
        onRetry={() => start.mutate()}
        error={start.error}
      />
    )
  }
  return (
    <EmptyState
      message="You have no Tier List yet."
      action={
        <Button variant="secondary" disabled={start.isPending} onClick={() => start.mutate()}>
          {start.isPending ? 'Starting' : 'Start a Tier List'}
        </Button>
      }
    />
  )
}

type OpenTierListQuery = ReturnType<typeof useOpenTierList>

/** Exactly one of: the offer to start a Tier List, the load error or the loading skeleton. */
function NoTierListState({ openTierList }: { openTierList: OpenTierListQuery }) {
  if (openTierList.data === null) {
    return <NoTierList />
  }
  if (openTierList.isError) {
    return (
      <ErrorState
        message={`The Tier List could not be loaded. ${failureReason(openTierList.error)}`}
        onRetry={() => void openTierList.refetch()}
        error={openTierList.error}
      />
    )
  }
  return <TierListSkeleton />
}

/** The Tier List, or the state that stands in for it under when the players were last updated. */
function TierListOrState() {
  const openTierList = useOpenTierList()
  const search = usePlayerSearch()

  if (openTierList.data) {
    return (
      <TierListBuilder
        key={openTierList.data.tierList.id}
        openTierList={openTierList.data}
        search={search}
      />
    )
  }
  return (
    <>
      <div className="min-h-4">
        {search.query.data && <LastUpdated at={search.query.data.data_updated_at} />}
      </div>
      <NoTierListState openTierList={openTierList} />
    </>
  )
}

/** The signed-in user's first Tier List, to rank players into tiers they name and order. */
export function TierListsPage() {
  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <title>Tier Lists · FPL Analytics</title>
      <header className="flex flex-col gap-2">
        <p className="text-xs font-medium text-muted-foreground">Tier Lists</p>
        <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
          Rank players your way. <span className="text-subtle">Name the tiers yourself.</span>
        </h1>
      </header>
      <TierListOrState />
    </PageContainer>
  )
}
