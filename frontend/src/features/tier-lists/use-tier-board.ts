import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'

import type { Tier } from '@/stores/tier-list-store'

import type { TierListEditor } from './use-tier-list-editor'

/** A player or a tier on the board: what is dragged, and what it is dropped on. */
export type BoardItem = { playerId: number } | { tierKey: string }

type Spot = { tierKey: string; index: number }

/** The player's tier and his index in it. */
function spotOf(tiers: Tier[], playerId: number): Spot | undefined {
  for (const tier of tiers) {
    const index = tier.players.findIndex((player) => player.id === playerId)
    if (index !== -1) {
      return { tierKey: tier.key, index }
    }
  }
  return undefined
}

/** Where a player put on the target goes: the place of the player there, or the end of the tier. */
function destinationOf(tiers: Tier[], playerId: number, target: BoardItem): Spot | undefined {
  if ('playerId' in target) {
    return spotOf(tiers, target.playerId)
  }
  const tier = tiers.find(({ key }) => key === target.tierKey)
  const others = tier?.players.filter((player) => player.id !== playerId)
  return others && { tierKey: target.tierKey, index: others.length }
}

/**
 * The selected player and the moves on the board, made by dragging or by selecting. Each move puts
 * keyboard focus where the moved thing went.
 */
export function useTierBoard(editor: TierListEditor) {
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const boardRef = useRef<HTMLDivElement>(null)

  function focusIn(selector: string) {
    boardRef.current?.querySelector<HTMLElement>(selector)?.focus()
  }

  /** Puts the player on the target and clears the selection. Does nothing when he is there already. */
  function placePlayer(playerId: number, target: BoardItem) {
    const from = spotOf(editor.tiers, playerId)
    const to = destinationOf(editor.tiers, playerId, target)
    if (!from || !to || (from.tierKey === to.tierKey && from.index === to.index)) {
      return
    }
    flushSync(() => {
      editor.movePlayer(playerId, to.tierKey, to.index)
      setSelectedId(null)
    })
    focusIn(`[data-player-id="${playerId}"]`)
  }

  /**
   * Selects the player, or clears the selection when it is his. With another player selected,
   * that player takes his place.
   */
  function selectPlayer(playerId: number) {
    if (playerId === selectedId) {
      setSelectedId(null)
    } else if (selectedId !== null) {
      placePlayer(selectedId, { playerId })
    } else {
      setSelectedId(playerId)
    }
  }

  /**
   * Clears the selection. Keyboard focus goes to the player who was selected when the control
   * that held it is gone.
   */
  function clearSelection() {
    if (selectedId === null) {
      return
    }
    flushSync(() => setSelectedId(null))
    if (!boardRef.current?.contains(document.activeElement)) {
      focusIn(`[data-player-id="${selectedId}"]`)
    }
  }

  /** Moves the selected player to the end of the tier. */
  function selectTierEnd(tierKey: string) {
    if (selectedId !== null) {
      placePlayer(selectedId, { tierKey })
    }
  }

  /** Removes the player, and the selection when it is his. */
  function removePlayer(playerId: number) {
    editor.removePlayer(playerId)
    setSelectedId((selected) => (selected === playerId ? null : selected))
  }

  /**
   * Adds a tier at the bottom and selects the text of its name, ready to be typed over. Returns
   * the tier's key.
   */
  function addTier(): string {
    let key = ''
    flushSync(() => {
      key = editor.addTier()
    })
    boardRef.current?.querySelector<HTMLInputElement>(`[data-tier-key="${key}"] input`)?.select()
    return key
  }

  /** Moves the tier one place up (-1) or down (1). Does nothing at the top or bottom. */
  function shiftTier(tierKey: string, step: -1 | 1) {
    const index = editor.tiers.findIndex(({ key }) => key === tierKey) + step
    if (index < 0 || index >= editor.tiers.length) {
      return
    }
    flushSync(() => editor.moveTier(tierKey, index))
    focusIn(`[data-tier-key="${tierKey}"] [data-shift="${step}"]`)
  }

  /** Moves the dragged tier to the place of the tier it is dropped on. */
  function dropTier(tierKey: string, targetKey: string) {
    if (tierKey !== targetKey) {
      editor.moveTier(
        tierKey,
        editor.tiers.findIndex(({ key }) => key === targetKey),
      )
    }
  }

  /** Deletes the tier with its players, and clears the selection. */
  function deleteTier(tierKey: string) {
    flushSync(() => {
      editor.deleteTier(tierKey)
      setSelectedId(null)
    })
  }

  /** Puts keyboard focus on the tier's delete button, or on "Undo" when the tier is deleted. */
  function focusDeleteButton(tierKey: string) {
    const board = boardRef.current
    const button =
      board?.querySelector<HTMLElement>(`[data-tier-key="${tierKey}"] [data-delete]`) ??
      board?.querySelector<HTMLElement>('[data-undo]')
    button?.focus()
  }

  /** Puts the deleted tier back, with keyboard focus on its delete button. */
  function restoreTier() {
    const tierKey = editor.deletedTier?.tier.key
    if (tierKey !== undefined) {
      flushSync(() => editor.restoreTier())
      focusDeleteButton(tierKey)
    }
  }

  return {
    boardRef,
    selectedId,
    selectPlayer,
    selectTierEnd,
    clearSelection,
    placePlayer,
    removePlayer,
    addTier,
    shiftTier,
    dropTier,
    deleteTier,
    restoreTier,
    focusDeleteButton,
  }
}

export type TierBoardMoves = ReturnType<typeof useTierBoard>
