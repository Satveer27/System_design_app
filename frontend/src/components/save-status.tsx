import { Check, CircleAlert, RefreshCw } from 'lucide-react'

import { failureReason } from '@/api/client'
import { Button } from '@/components/ui/button'

export type SaveState = 'saving' | 'saved' | 'failed'

type SaveStatusProps = {
  state: SaveState
  error: Error | null
  /** What the page says after "Not saved" and the reason. */
  failedNote: string
  onRetry: () => void
}

/** Whether every edit is saved, an edit is waiting or being saved, or the last save failed, with a retry. */
export function SaveStatus({ state, error, failedNote, onRetry }: SaveStatusProps) {
  if (state === 'failed') {
    return (
      <div role="alert" className="flex flex-wrap items-center gap-x-3 gap-y-2 text-xs">
        <p className="flex items-center gap-1.5">
          <CircleAlert aria-hidden className="size-3.5 shrink-0 text-bad" />
          Not saved. {failureReason(error)} {failedNote}
        </p>
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      </div>
    )
  }
  const Icon = state === 'saving' ? RefreshCw : Check

  return (
    <p role="status" className="flex items-center gap-1.5 text-xs text-muted-foreground">
      <Icon aria-hidden className="size-3.5" />
      {state === 'saving' ? 'Saving' : 'Saved'}
    </p>
  )
}
