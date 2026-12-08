import { X } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Toggle } from '@/components/ui/toggle'
import { PlayerIdentity } from '@/features/players/player-identity'
import { formatPrice } from '@/lib/format'
import type { SquadMember } from '@/stores/plan-store'

import { isStarter } from './placement'

type SelectedPlayerProps = {
  member: SquadMember | undefined
  captainId: number | null
  viceCaptainId: number | null
  onCaptain: (playerId: number) => void
  onViceCaptain: (playerId: number) => void
  onRemove: (playerId: number) => void
}

/**
 * The selected player with his price, the armbands a starter can be given and a button that
 * removes him, over how to move him. Without a selection, how to make one.
 */
export function SelectedPlayer({
  member,
  captainId,
  viceCaptainId,
  onCaptain,
  onViceCaptain,
  onRemove,
}: SelectedPlayerProps) {
  if (!member) {
    return (
      <p className="flex min-h-14 items-center text-xs text-muted-foreground">
        Drag a player onto another to swap them. Or select a player to move him, make him captain
        or remove him.
      </p>
    )
  }
  const { player } = member
  const starts = isStarter(member)

  return (
    <div className="flex flex-col gap-2 rounded-2xl border bg-card px-3 py-2">
      <div className="flex min-h-10 flex-wrap items-center justify-end gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1 basis-32">
          <PlayerIdentity player={player} withPosition />
        </div>
        <span className="font-mono text-[13px] tabular-nums">{formatPrice(player.price)}</span>
        <div className="flex items-center gap-2">
          {starts && (
            <>
              <Toggle
                variant="outline"
                size="sm"
                className="px-3"
                pressed={player.id === captainId}
                onPressedChange={(pressed) => pressed && onCaptain(player.id)}
              >
                Captain
              </Toggle>
              <Toggle
                variant="outline"
                size="sm"
                className="px-3"
                pressed={player.id === viceCaptainId}
                onPressedChange={(pressed) => pressed && onViceCaptain(player.id)}
              >
                Vice-captain
              </Toggle>
            </>
          )}
          <Button variant="secondary" size="sm" onClick={() => onRemove(player.id)}>
            <X aria-hidden />
            Remove
          </Button>
        </div>
      </div>
      <p className="text-xs text-muted-foreground">
        {starts
          ? 'Select a bench player to swap with him, or a free bench place to move him there.'
          : 'Select another player to swap with him, or a free place to move him there. Only a starter can be captain or vice-captain.'}
      </p>
    </div>
  )
}
