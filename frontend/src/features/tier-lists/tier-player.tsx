import { useDraggable, useDroppable } from '@dnd-kit/core'
import { X } from 'lucide-react'

import type { PlayerSummary } from '@/api/players'
import { PitchToken, TOKEN_SHAPE } from '@/components/pitch-token'
import { Button } from '@/components/ui/button'
import { PlayerIdentity } from '@/features/players/player-identity'
import { DROP_RING } from '@/lib/drag'
import { formatPrice } from '@/lib/format'
import { cn, FOCUS_RING } from '@/lib/utils'

import type { BoardItem } from './use-tier-board'

/** A token's place in a tier: 84px wide, or 60px in a window under 900px. */
const PLACE = 'flex w-21 justify-center max-[900px]:w-15'

type TierPlayerProps = {
  player: PlayerSummary
  selected: boolean
  arriving: boolean
  onSelect: () => void
}

/** A player's token in a tier. It can be dragged, and another player can be dropped on it. */
export function TierPlayer({ player, selected, arriving, onSelect }: TierPlayerProps) {
  const item: BoardItem = { playerId: player.id }
  const id = `player-${player.id}`
  const droppable = useDroppable({ id, data: item })
  const draggable = useDraggable({ id, data: item })

  function setTokenRef(token: HTMLButtonElement | null) {
    draggable.setNodeRef(token)
    droppable.setNodeRef(token)
  }

  return (
    <li className={PLACE}>
      <PitchToken
        ref={setTokenRef}
        {...draggable.listeners}
        data-player-id={player.id}
        player={player}
        selected={selected}
        arriving={arriving}
        onSelect={onSelect}
        className={cn(
          'touch-none',
          droppable.isOver && !draggable.isDragging && DROP_RING,
          draggable.isDragging && 'opacity-40',
        )}
      />
    </li>
  )
}

type TierEndProps = {
  /** What choosing the place does, naming the selected player and the tier. */
  actionLabel: string
  onChoose: () => void
}

/** The free place after a tier's last player, where the selected player can be moved. */
export function TierEnd({ actionLabel, onChoose }: TierEndProps) {
  return (
    <li className={PLACE}>
      <button
        type="button"
        aria-label={actionLabel}
        onClick={onChoose}
        className={cn('rounded-lg', TOKEN_SHAPE, FOCUS_RING)}
      >
        <span className="h-[55px] w-10 rounded-[6px] border border-dashed border-foreground/60" />
        <span className="text-xs leading-5 text-muted-foreground">Here</span>
      </button>
    </li>
  )
}

type SelectedTierPlayerProps = { player: PlayerSummary; onRemove: () => void }

/** The selected player with his price and a button that removes him, over how to move him. */
export function SelectedTierPlayer({ player, onRemove }: SelectedTierPlayerProps) {
  return (
    <div className="flex flex-col gap-2 rounded-2xl bg-surface-2 px-3 py-2">
      <div className="flex min-h-10 flex-wrap items-center justify-end gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1 basis-32">
          <PlayerIdentity player={player} withPosition />
        </div>
        <span className="font-mono text-[13px] tabular-nums">{formatPrice(player.price)}</span>
        <Button variant="secondary" size="sm" onClick={onRemove}>
          <X aria-hidden />
          Remove
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        Select another player to take his place, or &ldquo;Here&rdquo; to move him to the end of a
        tier.
      </p>
    </div>
  )
}
