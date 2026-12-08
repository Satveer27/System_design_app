import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'

import type { Place } from '@/stores/plan-store'

import { canStartWithoutSwap, swapChangesPlan } from './placement'
import type { PlanEditor } from './use-plan-editor'

/** What a player is moved onto: another player, or a free place. */
export type MoveTarget = { playerId: number } | { place: Place }

/**
 * The player selected on the pitch or the bench, and the moves made by selecting or dropping:
 * onto another player the two swap, onto a free place the player moves there.
 */
export function usePitchMoves(editor: PlanEditor) {
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const pitchRef = useRef<HTMLDivElement>(null)

  /** Makes the move, clears the selection and puts keyboard focus on the player in his new place. */
  function finishMove(playerId: number, makeMove: () => void) {
    flushSync(() => {
      makeMove()
      setSelectedId(null)
    })
    pitchRef.current?.querySelector<HTMLElement>(`[data-player-id="${playerId}"]`)?.focus()
  }

  function swap(playerId: number, targetId: number) {
    finishMove(playerId, () => editor.swap(playerId, targetId))
  }

  function moveTo(playerId: number, place: Place) {
    finishMove(playerId, () => editor.move(playerId, place))
  }

  /**
   * Selects the player, or clears the selection when it is his. With another player selected the
   * two swap; two starters have nothing to swap, so the selection passes to him.
   */
  function selectPlayer(playerId: number) {
    if (playerId === selectedId) {
      setSelectedId(null)
    } else if (selectedId !== null && swapChangesPlan(editor.squad, selectedId, playerId)) {
      swap(selectedId, playerId)
    } else {
      setSelectedId(playerId)
    }
  }

  /** Moves the selected player to the free place. */
  function selectPlace(place: Place) {
    if (selectedId !== null) {
      moveTo(selectedId, place)
    }
  }

  /** Drops the dragged player on the target. A drop that would change nothing does nothing. */
  function drop(playerId: number, target: MoveTarget) {
    if ('playerId' in target) {
      if (swapChangesPlan(editor.squad, playerId, target.playerId)) {
        swap(playerId, target.playerId)
      }
    } else if (target.place.slot === 'bench' || canStartWithoutSwap(editor.squad, playerId)) {
      moveTo(playerId, target.place)
    }
  }

  /** Removes the player, and the selection when it is his. */
  function remove(playerId: number) {
    editor.remove(playerId)
    if (playerId === selectedId) {
      setSelectedId(null)
    }
  }

  return {
    pitchRef,
    selectedId,
    /** True when the selected player can take a free place in the starting eleven. */
    selectedCanStart: selectedId !== null && canStartWithoutSwap(editor.squad, selectedId),
    selectPlayer,
    selectPlace,
    drop,
    remove,
  }
}

export type PitchMoves = ReturnType<typeof usePitchMoves>
