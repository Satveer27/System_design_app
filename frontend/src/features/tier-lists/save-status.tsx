import { Check, CircleAlert, RefreshCw } from 'lucide-react'

import { ApiError } from '@/api/client'
import { Button } from '@/components/ui/button'

import type { SaveState } from './use-autosave'

type SaveStatusProps = { state: SaveState; error: Error | null; onRetry: () => void }

/** What stopped the save: the server's answer, or no answer at all. */
function reasonFor(error: Error | null) {
  return error instanceof ApiError
    ? 'The server answered with an error.'
    : 'The server could not be reached.'
}

/** Whether the Tier List is saved, being saved, or failed to save with a retry. */
export function SaveStatus({ state, error, onRetry }: SaveStatusProps) {
  if (state === 'failed') {
    return (
      <div role="alert" className="flex flex-wrap items-center gap-x-3 gap-y-2 text-xs">
        <p className="flex items-center gap-1.5">
          <CircleAlert aria-hidden className="size-3.5 shrink-0 text-bad" />
          Not saved. {reasonFor(error)} Your edits are still on this page.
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
