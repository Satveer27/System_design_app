import {
  type Announcements,
  DndContext,
  type DragEndEvent,
  DragOverlay,
  PointerSensor,
  pointerWithin,
  useDroppable,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import { type ReactNode, useState } from 'react'

import { type Armband, TOKEN_SHAPE, TokenFace } from '@/components/pitch-token'
import { POSITIONS } from '@/lib/positions'
import { cn } from '@/lib/utils'
import type { Place, SquadMember } from '@/stores/plan-store'

import { DROP_RING, EmptyPlace, FreePlace, PlayerPlace } from './pitch-places'
import { BENCH_ORDERS, canStartWithoutSwap, isStarter, PITCH } from './placement'
import type { MoveTarget, PitchMoves } from './use-pitch-moves'

const STRIPES =
  'bg-[repeating-linear-gradient(180deg,transparent_0_63px,color-mix(in_srgb,var(--text)_2.5%,transparent)_63px_126px)]'
const LINE = 'absolute left-1/2 -translate-x-1/2 border border-foreground/16'
const ROW = 'relative flex min-h-[100px] items-start'
const DRAG_STARTS_AFTER_PX = 8

const SAY_NOTHING = () => undefined
const NO_ANNOUNCEMENTS: Announcements = {
  onDragStart: SAY_NOTHING,
  onDragOver: SAY_NOTHING,
  onDragEnd: SAY_NOTHING,
  onDragCancel: SAY_NOTHING,
}

/**
 * The touchline, the penalty area at the goalkeeper's end and half of the centre circle. The
 * touchline shows the drop ring while the pitch is the drop target.
 */
function PitchLines({ isDropTarget }: { isDropTarget: boolean }) {
  return (
    <div
      aria-hidden
      className={cn(
        'pointer-events-none absolute inset-3 rounded-xl border border-foreground/16',
        isDropTarget && DROP_RING,
      )}
    >
      <div className={cn(LINE, 'top-0 h-20 w-48 border-t-0')} />
      <div className={cn(LINE, 'bottom-0 h-12 w-24 rounded-t-full border-b-0')} />
    </div>
  )
}

type LineupProps = {
  squad: SquadMember[]
  moves: PitchMoves
  /** The list item of a player's token. */
  playerPlace: (member: SquadMember) => ReactNode
}

/**
 * The starters in a row per position. A bench player dropped on the pitch itself starts when the
 * eleven has room, and the selected one gets a free place in his row to move to.
 */
function StartingEleven({ squad, moves, playerPlace }: LineupProps) {
  const target: MoveTarget = { place: PITCH }
  const { setNodeRef, isOver, active } = useDroppable({ id: 'pitch', data: target })
  const starters = squad.filter(isStarter)
  const selected = squad.find(({ player }) => player.id === moves.selectedId)
  const draggedCanStart = active !== null && canStartWithoutSwap(squad, Number(active.id))

  return (
    <section
      ref={setNodeRef}
      aria-label="Starting eleven"
      className={cn('relative flex flex-col gap-3 bg-pitch px-1 pt-7 pb-5', STRIPES)}
    >
      <PitchLines isDropTarget={isOver && draggedCanStart} />
      {POSITIONS.map(({ code, name }) => {
        const row = starters.filter((member) => member.player.position === code)
        const selectedCanStartHere = moves.selectedCanStart && selected?.player.position === code
        return (
          <ul key={code} aria-label={name} className={ROW}>
            {row.map(playerPlace)}
            {selectedCanStartHere && (
              <FreePlace
                place={PITCH}
                label="Start"
                actionLabel={`Move ${selected.player.web_name} to the starting eleven`}
                onChoose={() => moves.selectPlace(PITCH)}
              />
            )}
            {row.length === 0 && !selectedCanStartHere && <EmptyPlace label={code} />}
          </ul>
        )
      })}
    </section>
  )
}

/** The four bench places in order, each with its player or free. */
function Bench({ squad, moves, playerPlace }: LineupProps) {
  const selected = squad.find(({ player }) => player.id === moves.selectedId)

  return (
    <section aria-labelledby="bench-heading" className="border-t bg-surface-2 px-1 pt-3 pb-4">
      <h2 id="bench-heading" className="mb-3 text-center text-xs font-medium text-muted-foreground">
        Bench
      </h2>
      <ol className={ROW}>
        {BENCH_ORDERS.map((order) => {
          const member = squad.find(({ place }) => place.bench_order === order)
          if (member) {
            return playerPlace(member)
          }
          const place: Place = { slot: 'bench', bench_order: order }
          return (
            <FreePlace
              key={`free-${order}`}
              place={place}
              label={`Bench ${order}`}
              actionLabel={selected && `Move ${selected.player.web_name} to bench place ${order}`}
              onChoose={() => moves.selectPlace(place)}
            />
          )
        })}
      </ol>
    </section>
  )
}

type PlanPitchProps = {
  squad: SquadMember[]
  captainId: number | null
  viceCaptainId: number | null
  /** The players who pop in, as the last ones to take their place. */
  arrivedIds: number[]
  moves: PitchMoves
}

/**
 * The starting eleven on the pitch, over the bench in its order. A player is moved by dragging
 * his token, or by selecting him and then another player or a free place.
 */
export function PlanPitch({ squad, captainId, viceCaptainId, arrivedIds, moves }: PlanPitchProps) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: DRAG_STARTS_AFTER_PX } }),
  )
  const [draggedId, setDraggedId] = useState<number | null>(null)
  const dragged = squad.find(({ player }) => player.id === draggedId)

  function armbandOf(playerId: number): Armband | undefined {
    if (playerId === captainId) return 'captain'
    if (playerId === viceCaptainId) return 'vice-captain'
    return undefined
  }

  function endDrag({ active, over }: DragEndEvent) {
    setDraggedId(null)
    const target = over?.data.current as MoveTarget | undefined
    if (target) {
      moves.drop(Number(active.id), target)
    }
  }

  function playerPlace(member: SquadMember) {
    const { id } = member.player
    return (
      <PlayerPlace
        key={id}
        member={member}
        armband={armbandOf(id)}
        selected={id === moves.selectedId}
        arriving={arrivedIds.includes(id)}
        onSelect={() => moves.selectPlayer(id)}
      />
    )
  }

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={pointerWithin}
      accessibility={{ announcements: NO_ANNOUNCEMENTS }}
      onDragStart={({ active }) => setDraggedId(Number(active.id))}
      onDragEnd={endDrag}
      onDragCancel={() => setDraggedId(null)}
    >
      <div ref={moves.pitchRef} className="overflow-hidden rounded-3xl border">
        <StartingEleven squad={squad} moves={moves} playerPlace={playerPlace} />
        <Bench squad={squad} moves={moves} playerPlace={playerPlace} />
      </div>
      <DragOverlay dropAnimation={null}>
        {dragged && (
          <div className={cn('cursor-grabbing', TOKEN_SHAPE)}>
            <TokenFace
              player={dragged.player}
              armband={armbandOf(dragged.player.id)}
              portraitClassName="shadow-(--shadow-float)"
            />
          </div>
        )}
      </DragOverlay>
    </DndContext>
  )
}
