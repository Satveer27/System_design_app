import { useDraggable, useDroppable } from '@dnd-kit/core'

import { type Armband, PitchToken, TOKEN_SHAPE } from '@/components/pitch-token'
import { cn, FOCUS_RING } from '@/lib/utils'
import type { Place, SquadMember } from '@/stores/plan-store'

import type { MoveTarget } from './use-pitch-moves'

/** The ring of the place a dragged player would be dropped on. */
export const DROP_RING = 'ring-2 ring-foreground/60'

const PLACE = 'flex min-w-0 flex-1 justify-center'
const OUTLINE = 'h-[55px] w-10 rounded-[6px] border border-dashed border-foreground/25'
const PLACE_LABEL = 'text-xs leading-5 text-muted-foreground'

/** A dashed outline where a position has no starter yet. */
export function EmptyPlace({ label }: { label: string }) {
  return (
    <li className={PLACE}>
      <span className={TOKEN_SHAPE}>
        <span className={OUTLINE} />
        <span className={PLACE_LABEL}>{label}</span>
      </span>
    </li>
  )
}

type FreePlaceProps = {
  place: Place
  label: string
  /** What choosing the place does, naming the selected player. Without it the place cannot be chosen. */
  actionLabel: string | undefined
  onChoose: () => void
}

/** A free place: a dragged player can be dropped on it, and the selected player moved to it. */
export function FreePlace({ place, label, actionLabel, onChoose }: FreePlaceProps) {
  const target: MoveTarget = { place }
  const { setNodeRef, isOver } = useDroppable({
    id: `${place.slot}-${place.bench_order}`,
    data: target,
  })

  return (
    <li ref={setNodeRef} className={PLACE}>
      <button
        type="button"
        disabled={actionLabel === undefined}
        aria-label={actionLabel}
        onClick={onChoose}
        className={cn('rounded-lg', TOKEN_SHAPE, FOCUS_RING)}
      >
        <span
          className={cn(OUTLINE, actionLabel && 'border-foreground/60', isOver && DROP_RING)}
        />
        <span className={PLACE_LABEL}>{label}</span>
      </button>
    </li>
  )
}

type PlayerPlaceProps = {
  member: SquadMember
  armband: Armband | undefined
  selected: boolean
  arriving: boolean
  onSelect: () => void
}

/** A player's token. It can be dragged, and another player can be dropped on it. */
export function PlayerPlace({ member, armband, selected, arriving, onSelect }: PlayerPlaceProps) {
  const { player } = member
  const target: MoveTarget = { playerId: player.id }
  const droppable = useDroppable({ id: player.id, data: target })
  const draggable = useDraggable({ id: player.id })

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
        armband={armband}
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
