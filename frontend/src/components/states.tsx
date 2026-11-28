import { CircleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

import { Aurora } from '@/components/aurora'
import { BentoGrid, Tile } from '@/components/bento'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

export function LoadingTiles() {
  return (
    <BentoGrid role="status" aria-label="Loading">
      <Skeleton className="col-span-12 h-48 rounded-2xl md:col-span-6" />
      <Skeleton className="col-span-12 h-48 rounded-2xl md:col-span-6" />
      <Skeleton className="col-span-12 h-24 rounded-2xl" />
    </BentoGrid>
  )
}

export function EmptyState({ message, action }: { message: string; action: ReactNode }) {
  return (
    <div className="relative isolate py-12">
      <Aurora />
      <Tile className="mx-auto flex max-w-md flex-col items-center gap-4 text-center">
        <p>{message}</p>
        {action}
      </Tile>
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <Tile role="alert" className="flex flex-col items-center gap-4 text-center">
      <p className="flex items-center gap-2">
        <CircleAlert aria-hidden className="size-4 shrink-0 text-bad" />
        {message}
      </p>
      <Button variant="secondary" onClick={onRetry}>
        Try again
      </Button>
    </Tile>
  )
}
