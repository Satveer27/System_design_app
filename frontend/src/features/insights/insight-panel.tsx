import type { UseQueryResult } from '@tanstack/react-query'
import { CircleAlert } from 'lucide-react'
import { type ReactNode, useId } from 'react'

import { Tile } from '@/components/bento'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

const SKELETON_ROWS = ['a', 'b', 'c', 'd', 'e']

type InsightPanelProps<T> = {
  title: string
  description: string
  query: UseQueryResult<T>
  className?: string
  children: (data: T) => ReactNode
}

/** A titled panel that shows its query's loading and error states, then its lists. */
export function InsightPanel<T>({
  title,
  description,
  query,
  className,
  children,
}: InsightPanelProps<T>) {
  const headingId = useId()

  return (
    <Tile aria-labelledby={headingId} className={className}>
      <h2 id={headingId} className="text-xl font-semibold tracking-[-0.03em]">
        {title}
      </h2>
      <p className="mt-1 text-muted-foreground">{description}</p>
      <div className="mt-5">
        <PanelContent query={query}>{children}</PanelContent>
      </div>
    </Tile>
  )
}

function PanelContent<T>({
  query,
  children,
}: Pick<InsightPanelProps<T>, 'query' | 'children'>) {
  if (query.isPending) {
    return <RowsSkeleton />
  }
  if (query.isError) {
    return <PanelError retrying={query.isFetching} onRetry={() => void query.refetch()} />
  }
  return children(query.data)
}

function RowsSkeleton() {
  return (
    <div role="status" aria-label="Loading" className="flex flex-col gap-2">
      {SKELETON_ROWS.map((key) => (
        <Skeleton key={key} className="h-11 rounded-xl" />
      ))}
    </div>
  )
}

function PanelError({ retrying, onRetry }: { retrying: boolean; onRetry: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-2xl bg-[var(--surface-2)] p-4"
    >
      <p className="flex items-start gap-2">
        <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-bad" />
        This list could not be loaded from the server.
      </p>
      <Button variant="secondary" size="sm" disabled={retrying} onClick={onRetry}>
        {retrying ? 'Trying again' : 'Try again'}
      </Button>
    </div>
  )
}
