import { createStore } from 'zustand'

import type { PlayerSummary } from '@/api/players'
import type { TierList, TierListWrite } from '@/api/tier-lists'

/** A tier as it is edited. `key` is made in the browser and stays the same across saves. */
export type Tier = { key: string; label: string; players: PlayerSummary[] }

type TierListContents = { name: string; tiers: Tier[] }

type TierListActions = {
  renameTierList: (name: string) => void
  /** Adds an empty tier at the bottom. */
  addTier: (key: string, label: string) => void
  renameTier: (tierKey: string, label: string) => void
  /** Moves the tier to the index, counted without it. */
  moveTier: (tierKey: string, index: number) => void
  /** Deletes the tier and takes its players out of the Tier List. */
  deleteTier: (tierKey: string) => void
  /** Adds the player at the end of the tier. */
  addPlayer: (player: PlayerSummary, tierKey: string) => void
  /** Moves the player to the index in the tier, counted without him. */
  movePlayer: (playerId: number, tierKey: string, index: number) => void
  removePlayer: (playerId: number) => void
}

export type TierListState = TierListContents & TierListActions

function inserted<Item>(items: Item[], item: Item, index: number): Item[] {
  return [...items.slice(0, index), item, ...items.slice(index)]
}

function withoutPlayer(tiers: Tier[], playerId: number): Tier[] {
  return tiers.map((tier) => ({
    ...tier,
    players: tier.players.filter((player) => player.id !== playerId),
  }))
}

/** The tiers with `change` applied to the players of the tier with the key. */
function withTierPlayers(
  tiers: Tier[],
  tierKey: string,
  change: (players: PlayerSummary[]) => PlayerSummary[],
): Tier[] {
  return tiers.map((tier) =>
    tier.key === tierKey ? { ...tier, players: change(tier.players) } : tier,
  )
}

/**
 * A store holding the Tier List as it is being edited. `players` are the Tier List's players in
 * any order.
 */
export function createTierListStore(tierList: TierList, players: PlayerSummary[]) {
  const byId = new Map(players.map((player) => [player.id, player]))

  return createStore<TierListState>()((set) => ({
    name: tierList.name,
    tiers: tierList.tiers.map((tier) => ({
      key: String(tier.id),
      label: tier.label,
      players: tier.player_ids.flatMap((id) => byId.get(id) ?? []),
    })),

    renameTierList: (name) => set({ name }),

    addTier: (key, label) =>
      set((state) => ({ tiers: [...state.tiers, { key, label, players: [] }] })),

    renameTier: (tierKey, label) =>
      set((state) => ({
        tiers: state.tiers.map((tier) => (tier.key === tierKey ? { ...tier, label } : tier)),
      })),

    moveTier: (tierKey, index) =>
      set((state) => {
        const moved = state.tiers.find((tier) => tier.key === tierKey)
        if (!moved) {
          return state
        }
        const others = state.tiers.filter((tier) => tier !== moved)
        return { tiers: inserted(others, moved, index) }
      }),

    deleteTier: (tierKey) =>
      set((state) => ({ tiers: state.tiers.filter((tier) => tier.key !== tierKey) })),

    addPlayer: (player, tierKey) =>
      set((state) => ({
        tiers: withTierPlayers(state.tiers, tierKey, (inTier) => [...inTier, player]),
      })),

    movePlayer: (playerId, tierKey, index) =>
      set((state) => {
        const moved = state.tiers
          .flatMap((tier) => tier.players)
          .find((player) => player.id === playerId)
        if (!moved) {
          return state
        }
        const others = withoutPlayer(state.tiers, playerId)
        return { tiers: withTierPlayers(others, tierKey, (inTier) => inserted(inTier, moved, index)) }
      }),

    removePlayer: (playerId) => set((state) => ({ tiers: withoutPlayer(state.tiers, playerId) })),
  }))
}

export type TierListStore = ReturnType<typeof createTierListStore>

/** The edited Tier List as the body of an update request. */
export function toTierListWrite(state: TierListContents): TierListWrite {
  return {
    name: state.name,
    tiers: state.tiers.map((tier) => ({
      label: tier.label,
      player_ids: tier.players.map((player) => player.id),
    })),
  }
}
