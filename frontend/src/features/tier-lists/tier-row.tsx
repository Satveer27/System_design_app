import { useDraggable, useDroppable } from '@dnd-kit/core'
import { ArrowDown, ArrowUp, GripVertical, Trash2 } from 'lucide-react'
import { useRef } from 'react'

import type { PlayerSummary } from '@/api/players'
import { Button } from '@/components/ui/button'
import { DROP_RING } from '@/lib/drag'
import { cn, FOCUS_RING } from '@/lib/utils'
import type { Tier } from '@/stores/tier-list-store'

import { NameField } from './name-field'
import { SelectedTierPlayer, TierEnd, TierPlayer } from './tier-player'
import type { BoardItem, TierBoardMoves } from './use-tier-board'
import { MAX_LABEL_LENGTH } from './use-tier-list-editor'

/** Under 640px a control takes touches 4px past each edge, which makes it 44px. */
const TOUCH_AREA = 'relative max-sm:after:absolute max-sm:after:-inset-1'

const DIRECTIONS = {
  up: { Icon: ArrowUp, step: -1 },
  down: { Icon: ArrowDown, step: 1 },
} as const

type ShiftButtonProps = {
  tier: Tier
  direction: keyof typeof DIRECTIONS
  /** The tier is at the end it would move towards. */
  atEnd: boolean
  onShift: (step: -1 | 1) => void
}

/** Moves the tier one place. At the end of the list it stays focusable and says it is disabled. */
function ShiftButton({ tier, direction, atEnd, onShift }: ShiftButtonProps) {
  const { Icon, step } = DIRECTIONS[direction]

  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={`Move tier ${tier.label} ${direction}`}
      aria-disabled={atEnd}
      data-shift={step}
      className={cn('aria-disabled:opacity-50', TOUCH_AREA)}
      onClick={() => onShift(step)}
    >
      <Icon aria-hidden />
    </Button>
  )
}

type TierRowProps = {
  tier: Tier
  isFirst: boolean
  isLast: boolean
  /** The selected player, whichever tier he is in. */
  selected: PlayerSummary | undefined
  arrivedId: number | null
  board: TierBoardMoves
  onRename: (label: string) => void
  onDelete: () => void
}

/**
 * One tier: its name and controls over its players in order. Under 640px the controls are on a
 * row of their own under the name. The handle drags the tier, and a player or another tier can be
 * dropped on it.
 */
export function TierRow({
  tier,
  isFirst,
  isLast,
  selected,
  arrivedId,
  board,
  onRename,
  onDelete,
}: TierRowProps) {
  const item: BoardItem = { tierKey: tier.key }
  const id = `tier-${tier.key}`
  const droppable = useDroppable({ id, data: item })
  const draggable = useDraggable({ id, data: item })
  const playersRef = useRef<HTMLUListElement>(null)
  const selectedIsHere = selected !== undefined && tier.players.includes(selected)
  const selectedIsLast = selected !== undefined && tier.players.at(-1) === selected

  function shift(step: -1 | 1) {
    board.shiftTier(tier.key, step)
  }

  /** Removes the selected player and moves keyboard focus to the tier's players. */
  function removeSelected(playerId: number) {
    board.removePlayer(playerId)
    playersRef.current?.focus()
  }

  return (
    <li
      ref={droppable.setNodeRef}
      data-tier-key={tier.key}
      className={cn(
        'flex flex-col gap-3 rounded-[20px] border bg-card p-3 sm:p-4',
        droppable.isOver && !draggable.isDragging && DROP_RING,
        draggable.isDragging && 'opacity-40',
      )}
    >
      <div className="flex items-center gap-1.5 max-sm:flex-wrap max-sm:gap-2">
        <span
          ref={draggable.setNodeRef}
          {...draggable.listeners}
          aria-hidden
          className="relative flex h-9 w-7 shrink-0 cursor-grab touch-none items-center justify-center text-muted-foreground transition-colors hover:text-foreground max-sm:after:absolute max-sm:after:-inset-y-1 max-sm:after:-right-1 max-sm:after:-left-3"
        >
          <GripVertical className="size-[18px]" />
        </span>
        <NameField
          name={tier.label}
          aria-label={`Name of tier ${tier.label}`}
          maxLength={MAX_LABEL_LENGTH}
          className="h-9 flex-1 font-semibold"
          onRename={onRename}
        />
        <div className="flex items-center gap-1.5 max-sm:basis-full max-sm:justify-end max-sm:gap-2">
          <ShiftButton tier={tier} direction="up" atEnd={isFirst} onShift={shift} />
          <ShiftButton tier={tier} direction="down" atEnd={isLast} onShift={shift} />
          <Button
            variant="ghost"
            size="icon"
            aria-label={`Delete tier ${tier.label}`}
            data-delete
            className={TOUCH_AREA}
            onClick={onDelete}
          >
            <Trash2 aria-hidden />
          </Button>
        </div>
      </div>
      <ul
        ref={playersRef}
        tabIndex={-1}
        aria-label={`Players in tier ${tier.label}`}
        className={cn('flex min-h-[100px] flex-wrap gap-y-3 rounded-lg', FOCUS_RING)}
      >
        {tier.players.map((player) => (
          <TierPlayer
            key={player.id}
            player={player}
            selected={player === selected}
            arriving={player.id === arrivedId}
            onSelect={() => board.selectPlayer(player.id)}
          />
        ))}
        {selected && !selectedIsLast && (
          <TierEnd
            actionLabel={`Move ${selected.web_name} to the end of tier ${tier.label}`}
            onChoose={() => board.selectTierEnd(tier.key)}
          />
        )}
        {tier.players.length === 0 && !selected && (
          <li className="flex items-center text-xs text-muted-foreground">
            No players yet. Drag one here, or add one from the list.
          </li>
        )}
      </ul>
      {selected && selectedIsHere && (
        <SelectedTierPlayer player={selected} onRemove={() => removeSelected(selected.id)} />
      )}
    </li>
  )
}
