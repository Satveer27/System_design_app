import { useState } from 'react'
import { useStore } from 'zustand'

import type { PlayerSummary } from '@/api/players'
import { createTierListStore, type Tier, type TierListState } from '@/stores/tier-list-store'

import { useAutosave } from './use-autosave'
import type { OpenTierList } from './use-open-tier-list'

/** The API's limits: tiers in a Tier List, and characters in its name and in a tier's name. */
export const MAX_TIERS = 10
export const MAX_NAME_LENGTH = 50
export const MAX_LABEL_LENGTH = 30
const NEW_TIER_LABEL = 'New tier'

/** A tier the last edit deleted, and the index it was at. */
export type DeletedTier = { tier: Tier; index: number }

/** The Tier List being edited. Each edit changes it at once and is saved soon after. */
export function useTierListEditor({ tierList, players }: OpenTierList) {
  const [store] = useState(() => createTierListStore(tierList, players))
  const name = useStore(store, (state) => state.name)
  const tiers = useStore(store, (state) => state.tiers)
  const [arrivedId, setArrivedId] = useState<number | null>(null)
  const [deletedTier, setDeletedTier] = useState<DeletedTier | null>(null)
  const { saveSoon, ...saving } = useAutosave(tierList.id, store)

  /**
   * Makes the edit and saves soon after. `arrived` is the player the edit put in a new place, and
   * `deleted` the tier it deleted.
   */
  function edit(
    makeEdit: (actions: TierListState) => void,
    arrived: number | null = null,
    deleted: DeletedTier | null = null,
  ) {
    makeEdit(store.getState())
    setArrivedId(arrived)
    setDeletedTier(deleted)
    saveSoon()
  }

  /** Adds an empty tier at the bottom and returns its key. */
  function addTier(): string {
    const key = crypto.randomUUID()
    edit((actions) => actions.addTier(key, NEW_TIER_LABEL))
    return key
  }

  /** Deletes the tier with its players. */
  function deleteTier(tierKey: string) {
    const tier = tiers.find(({ key }) => key === tierKey)
    if (tier) {
      edit((actions) => actions.deleteTier(tierKey), null, { tier, index: tiers.indexOf(tier) })
    }
  }

  /** Puts the deleted tier back where it was, with its players. */
  function restoreTier() {
    if (!deletedTier) {
      return
    }
    const { tier, index } = deletedTier
    edit((actions) => {
      actions.addTier(tier.key, tier.label)
      actions.moveTier(tier.key, index)
      tier.players.forEach((player) => actions.addPlayer(player, tier.key))
    })
  }

  return {
    name,
    tiers,
    /** The player who pops in, as the last one to take his place. */
    arrivedId,
    /** The tier that can be put back: the one the last edit deleted. */
    deletedTier,
    ...saving,
    renameTierList: (newName: string) => edit((actions) => actions.renameTierList(newName)),
    addTier,
    renameTier: (tierKey: string, label: string) =>
      edit((actions) => actions.renameTier(tierKey, label)),
    moveTier: (tierKey: string, index: number) =>
      edit((actions) => actions.moveTier(tierKey, index)),
    deleteTier,
    restoreTier,
    addPlayer: (player: PlayerSummary, tierKey: string) =>
      edit((actions) => actions.addPlayer(player, tierKey), player.id),
    movePlayer: (playerId: number, tierKey: string, index: number) =>
      edit((actions) => actions.movePlayer(playerId, tierKey, index), playerId),
    removePlayer: (playerId: number) => edit((actions) => actions.removePlayer(playerId)),
  }
}

export type TierListEditor = ReturnType<typeof useTierListEditor>
