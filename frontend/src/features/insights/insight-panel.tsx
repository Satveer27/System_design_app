import type { UseQueryResult } from '@tanstack/react-query'
import { type ReactNode, useId } from 'react'

import { Tile } from '@/components/bento'
import { ErrorState } from '@/components/states'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

const SKELETON_ROWS = ['a', 'b', 'c', 'd', 'e']

type InsightPanelProps<T> = {
  title: string
  description: string
  query: UseQueryResult<T>
  className?: string
  children: (data: T) => ReactNode
}

/** A titled panel that shows exactly one of: its lists, skeleton rows or the error. A failed refetch keeps the lists. */
export function InsightPanel<T>({
  title,
  description,
  query,
  className,
  children,
}: InsightPanelProps<T>) {
  const headingId = useId()

  return (
    <Tile aria-labelledby={headingId} className={cn('p-4 sm:p-6', className)}>
      <h2 id={headingId} className="text-xl font-semibold tracking-[-0.03em]">
        {title}
      </h2>
      <p className="mt-1 text-muted-foreground">{description}</p>
      <div className="mt-4">
        <PanelContent query={query}>{children}</PanelContent>
      </div>
    </Tile>
  )
}

function PanelContent<T>({
  query,
  children,
}: Pick<InsightPanelProps<T>, 'query' | 'children'>) {
  if (query.data !== undefined) {
    return children(query.data)
  }
  if (query.isPending) {
    return <RowsSkeleton />
  }
  return (
    <ErrorState
      nested
      message="This list could not be loaded from the server."
      onRetry={() => void query.refetch()}
    />
  )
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
