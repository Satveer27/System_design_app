import { Undo2 } from 'lucide-react'

import { Button } from '@/components/ui/button'
import type { Tier } from '@/stores/tier-list-store'

function playersOf({ players }: Tier): string {
  if (players.length === 0) {
    return ''
  }
  return players.length === 1 ? ' and its player' : ` and its ${players.length} players`
}

/** Says the tier was deleted, in the place it was, with a button that puts it back. */
export function DeletedTierNotice({ tier, onRestore }: { tier: Tier; onRestore: () => void }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-[20px] border border-dashed px-4 py-3 text-sm text-muted-foreground">
      <p className="min-w-0 wrap-anywhere">
        Tier {tier.label}
        {playersOf(tier)} deleted.
      </p>
      <Button
        variant="secondary"
        size="sm"
        aria-label={`Undo deleting tier ${tier.label}`}
        data-undo
        onClick={onRestore}
      >
        <Undo2 aria-hidden />
        Undo
      </Button>
    </li>
  )
}
