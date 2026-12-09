import { CircleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

import { isUnauthorised } from '@/api/client'
import { BentoGrid, Tile } from '@/components/bento'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

/** The browser tab title and the page's hidden `h1`, for a state that stands in for a page. */
export function PageTitle({ title }: { title: string }) {
  return (
    <>
      <title>{`${title} · FPL Analytics`}</title>
      <h1 className="sr-only">{title}</h1>
    </>
  )
}

export function LoadingTiles() {
  return (
    <BentoGrid role="status" aria-label="Loading">
      <Skeleton className="col-span-12 h-48 rounded-3xl md:col-span-6" />
      <Skeleton className="col-span-12 h-48 rounded-3xl md:col-span-6" />
      <Skeleton className="col-span-12 h-24 rounded-3xl" />
    </BentoGrid>
  )
}

export function EmptyState({ message, action }: { message: string; action: ReactNode }) {
  return (
    <div className="py-12">
      <Tile className="mx-auto flex max-w-md flex-col items-center gap-4 text-center">
        <p>{message}</p>
        {action}
      </Tile>
    </div>
  )
}

type ErrorStateProps = {
  message: string
  onRetry: () => void
  /** The failure behind the message. After a 401 there is no retry: the page sends the user to sign in. */
  error?: Error | null
  /** Renders as a panel inside a panel: left-aligned on `--surface-2`. */
  nested?: boolean
}

export function ErrorState({ message, onRetry, error, nested = false }: ErrorStateProps) {
  const isSignedOut = isUnauthorised(error)

  return (
    <Tile
      role="alert"
      className={cn(
        'flex flex-col items-center gap-4 text-center',
        nested && 'items-start gap-3 rounded-2xl border-0 bg-surface-2 p-4 text-left',
      )}
    >
      <p className="flex items-start gap-2">
        <CircleAlert aria-hidden className="h-5 w-4 shrink-0 text-bad" />
        {isSignedOut ? 'You are signed out. Taking you to sign in.' : message}
      </p>
      {!isSignedOut && (
        <Button variant="secondary" size={nested ? 'sm' : 'default'} onClick={onRetry}>
          Try again
        </Button>
      )}
    </Tile>
  )
}
