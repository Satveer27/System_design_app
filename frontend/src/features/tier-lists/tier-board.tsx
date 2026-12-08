import {
  type CollisionDetection,
  DndContext,
  type DragEndEvent,
  DragOverlay,
  pointerWithin,
} from '@dnd-kit/core'
import { useState } from 'react'

import type { PlayerSummary } from '@/api/players'
import { TOKEN_SHAPE, TokenFace } from '@/components/pitch-token'
import { NO_ANNOUNCEMENTS, usePointerDrag } from '@/lib/drag'
import { cn } from '@/lib/utils'
import type { Tier } from '@/stores/tier-list-store'

import { DeletedTierNotice } from './deleted-tier-notice'
import { TierRow } from './tier-row'
import type { BoardItem, TierBoardMoves } from './use-tier-board'
import type { DeletedTier } from './use-tier-list-editor'

function isTier(item: BoardItem): item is { tierKey: string } {
  return 'tierKey' in item
}

/** The drop targets under the pointer, nearest first. A dragged tier is only dropped on tiers. */
const dropTargets: CollisionDetection = (args) => {
  if (!isTier(args.active.data.current as BoardItem)) {
    return pointerWithin(args)
  }
  const tiers = args.droppableContainers.filter((target) =>
    isTier(target.data.current as BoardItem),
  )
  return pointerWithin({ ...args, droppableContainers: tiers })
}

type DragGhostProps = { dragged: BoardItem; tiers: Tier[]; players: PlayerSummary[] }

/** What follows the pointer during a drag: the player's token, or the tier's name. */
function DragGhost({ dragged, tiers, players }: DragGhostProps) {
  if (isTier(dragged)) {
    const tier = tiers.find(({ key }) => key === dragged.tierKey)
    return (
      <div className="flex h-9 w-max max-w-64 cursor-grabbing items-center rounded-full border border-border-strong bg-popover px-4 text-sm font-semibold shadow-(--shadow-float)">
        <span className="truncate">{tier?.label}</span>
      </div>
    )
  }
  const player = players.find(({ id }) => id === dragged.playerId)
  if (!player) {
    return null
  }
  return (
    <div className={cn('cursor-grabbing', TOKEN_SHAPE)}>
      <TokenFace player={player} portraitClassName="shadow-(--shadow-float)" />
    </div>
  )
}

type TierBoardProps = {
  tiers: Tier[]
  arrivedId: number | null
  /** The tier that can be put back, shown in the place it was. */
  deletedTier: DeletedTier | null
  board: TierBoardMoves
  onRenameTier: (tierKey: string, label: string) => void
  onDeleteTier: (tier: Tier) => void
  onRestoreTier: () => void
}

/**
 * The tiers in order, each with its players. A player is moved by dragging his token, or by
 * selecting him and then another player or the end of a tier. A tier is moved by dragging its
 * handle, or with its buttons.
 */
export function TierBoard({
  tiers,
  arrivedId,
  deletedTier,
  board,
  onRenameTier,
  onDeleteTier,
  onRestoreTier,
}: TierBoardProps) {
  const sensors = usePointerDrag()
  const [dragged, setDragged] = useState<BoardItem | null>(null)
  const players = tiers.flatMap((tier) => tier.players)
  const selected = players.find(({ id }) => id === board.selectedId)

  function endDrag({ active, over }: DragEndEvent) {
    setDragged(null)
    const moved = active.data.current as BoardItem
    const target = over?.data.current as BoardItem | undefined
    if (!target) {
      return
    }
    if (!isTier(moved)) {
      board.placePlayer(moved.playerId, target)
    } else if (isTier(target)) {
      board.dropTier(moved.tierKey, target.tierKey)
    }
  }

  const rows = tiers.map((tier, index) => (
    <TierRow
      key={tier.key}
      tier={tier}
      isFirst={index === 0}
      isLast={index === tiers.length - 1}
      selected={selected}
      arrivedId={arrivedId}
      board={board}
      onRename={(label) => onRenameTier(tier.key, label)}
      onDelete={() => onDeleteTier(tier)}
    />
  ))
  if (deletedTier) {
    rows.splice(
      deletedTier.index,
      0,
      <DeletedTierNotice key="deleted" tier={deletedTier.tier} onRestore={onRestoreTier} />,
    )
  }

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={dropTargets}
      accessibility={{ announcements: NO_ANNOUNCEMENTS }}
      onDragStart={({ active }) => setDragged(active.data.current as BoardItem)}
      onDragEnd={endDrag}
      onDragCancel={() => setDragged(null)}
    >
      <div
        ref={board.boardRef}
        role="group"
        aria-label="Tiers"
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            board.clearSelection()
          }
        }}
      >
        {rows.length === 0 ? (
          <p className="rounded-[20px] border border-dashed p-4 text-sm text-muted-foreground">
            This Tier List has no tiers. Add one to start ranking players.
          </p>
        ) : (
          <ol className="flex flex-col gap-3">{rows}</ol>
        )}
      </div>
      <DragOverlay dropAnimation={null}>
        {dragged && <DragGhost dragged={dragged} tiers={tiers} players={players} />}
      </DragOverlay>
    </DndContext>
  )
}
