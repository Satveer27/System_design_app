import { ChevronRight } from 'lucide-react'
import { Link, useParams } from 'react-router'

import { ApiError, failureReason } from '@/api/client'
import type { SharedTierList } from '@/api/tier-lists'
import { PageContainer } from '@/components/app-shell'
import { TextLink } from '@/components/form'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

import { DownloadImageButton } from './download-image-button'
import { SharedTier } from './shared-tier'
import { useSharedTierList } from './use-shared-tier-list'

function SharedTierListSkeleton() {
  return (
    <div role="status" aria-label="Loading the Tier List" className="flex flex-col gap-6">
      <Skeleton className="h-20 max-w-md rounded-2xl" />
      <div className="flex flex-col gap-3">
        <Skeleton className="h-[132px] rounded-[20px]" />
        <Skeleton className="h-[132px] rounded-[20px]" />
        <Skeleton className="h-[132px] rounded-[20px]" />
      </div>
    </div>
  )
}

/** Says no Tier List is shared at this link, with the way to the home page. */
function NotShared() {
  return (
    <>
      <title>Tier List not found · FPL Analytics</title>
      <EmptyState
        message="No Tier List is shared at this link. The link is wrong, or its owner stopped sharing it."
        action={
          <Button asChild variant="secondary">
            <Link to="/">Go to the home page</Link>
          </Button>
        }
      />
    </>
  )
}

/** The Tier List's name and owner's username over its tiers, with the image download. */
function SharedTierListView({ tierList }: { tierList: SharedTierList }) {
  return (
    <>
      <title>{`${tierList.name} · Tier List · FPL Analytics`}</title>
      <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
        <div className="flex min-w-0 flex-col gap-2">
          <p className="text-xs font-medium text-muted-foreground">Tier List</p>
          <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em] wrap-anywhere">
            {tierList.name}
          </h1>
          {tierList.owner_username !== null && (
            <p className="text-muted-foreground">by {tierList.owner_username}</p>
          )}
        </div>
        <DownloadImageButton tierList={tierList} />
      </header>
      {tierList.tiers.length === 0 ? (
        <p className="rounded-[20px] border border-dashed p-4 text-muted-foreground">
          This Tier List has no tiers.
        </p>
      ) : (
        <ol className="flex flex-col gap-3">
          {tierList.tiers.map((tier, index) => (
            <SharedTier key={index} tier={tier} />
          ))}
        </ol>
      )}
      <TextLink to="/tier-lists" className="inline-flex min-h-11 items-center gap-1 self-start">
        Make your own Tier List
        <ChevronRight aria-hidden className="size-4" />
      </TextLink>
    </>
  )
}

/** Exactly one of: the shared Tier List, the not-found message, the load error or the skeleton. */
function SharedTierListOrState({ token }: { token: string }) {
  const shared = useSharedTierList(token)

  if (shared.data) {
    return <SharedTierListView tierList={shared.data} />
  }
  if (shared.error instanceof ApiError && shared.error.status === 404) {
    return <NotShared />
  }
  return (
    <>
      <title>Tier List · FPL Analytics</title>
      {shared.isError ? (
        <ErrorState
          message={`The Tier List could not be loaded. ${failureReason(shared.error)}`}
          onRetry={() => void shared.refetch()}
        />
      ) : (
        <SharedTierListSkeleton />
      )}
    </>
  )
}

/** A shared Tier List, read-only, for anyone with its share link. */
export function SharedTierListPage() {
  const { token = '' } = useParams()

  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <SharedTierListOrState token={token} />
    </PageContainer>
  )
}
