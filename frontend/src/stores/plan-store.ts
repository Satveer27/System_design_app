import { createStore } from 'zustand'

import type { Plan, PlanPlayer, PlanUpdate } from '@/api/plans'
import type { PlayerSummary } from '@/api/players'

/** Where a player sits in a Plan: the starting eleven, or the bench with his order on it. */
export type Place = Pick<PlanPlayer, 'slot' | 'bench_order'>

export type SquadMember = { player: PlayerSummary; place: Place }

/** The IDs of two players who exchange places. */
export type Swap = [number, number]

type PlanContents = {
  name: string
  squad: SquadMember[]
  captainId: number | null
  viceCaptainId: number | null
  chip: Plan['chip']
}

type Lineup = Pick<PlanContents, 'squad' | 'captainId' | 'viceCaptainId'>

type PlanActions = {
  addPlayer: (player: PlayerSummary, place: Place) => void
  /** Removes the player, and the captaincy or vice-captaincy he holds. */
  removePlayer: (playerId: number) => void
  /** Moves the player to a free place. On the bench he gives up the captaincy or vice-captaincy he holds. */
  movePlayer: (playerId: number, place: Place) => void
  /**
   * The two players exchange places. A captain or vice-captain who goes to the bench hands his
   * role to the player who comes on.
   */
  swapPlayers: (firstId: number, secondId: number) => void
  /** Makes each pair exchange places in turn, as `swapPlayers` does. */
  changeFormation: (swaps: Swap[]) => void
  /** Makes the player captain. A vice-captain made captain hands his role to the old captain. */
  setCaptain: (playerId: number) => void
  /** Makes the player vice-captain. A captain made vice-captain hands his role to the old vice-captain. */
  setViceCaptain: (playerId: number) => void
}

type PlanState = PlanContents & PlanActions

function withoutPlayer(playerId: number, heldBy: number | null): number | null {
  return heldBy === playerId ? null : heldBy
}

function swapped(lineup: Lineup, [firstId, secondId]: Swap): Lineup {
  const first = lineup.squad.find((member) => member.player.id === firstId)
  const second = lineup.squad.find((member) => member.player.id === secondId)
  if (!first || !second) {
    return lineup
  }
  const [starter, other] = first.place.slot === 'pitch' ? [first, second] : [second, first]
  const starterIsBenched = starter.place.slot !== other.place.slot
  const heldAfter = (heldBy: number | null) =>
    starterIsBenched && heldBy === starter.player.id ? other.player.id : heldBy

  return {
    squad: lineup.squad.map((member) => {
      if (member === first) return { ...member, place: second.place }
      if (member === second) return { ...member, place: first.place }
      return member
    }),
    captainId: heldAfter(lineup.captainId),
    viceCaptainId: heldAfter(lineup.viceCaptainId),
  }
}

/** A store holding the Plan as it is being edited. `players` are the Plan's players in any order. */
export function createPlanStore(plan: Plan, players: PlayerSummary[]) {
  const byId = new Map(players.map((player) => [player.id, player]))

  return createStore<PlanState>()((set) => ({
    name: plan.name,
    squad: plan.players.flatMap(({ player_id, slot, bench_order }) => {
      const player = byId.get(player_id)
      return player ? [{ player, place: { slot, bench_order } }] : []
    }),
    captainId: plan.captain_id,
    viceCaptainId: plan.vice_captain_id,
    chip: plan.chip,

    addPlayer: (player, place) =>
      set((state) => ({ squad: [...state.squad, { player, place }] })),

    removePlayer: (playerId) =>
      set((state) => ({
        squad: state.squad.filter((member) => member.player.id !== playerId),
        captainId: withoutPlayer(playerId, state.captainId),
        viceCaptainId: withoutPlayer(playerId, state.viceCaptainId),
      })),

    movePlayer: (playerId, place) =>
      set((state) => {
        const squad = state.squad.map((member) =>
          member.player.id === playerId ? { ...member, place } : member,
        )
        if (place.slot === 'pitch') {
          return { squad }
        }
        return {
          squad,
          captainId: withoutPlayer(playerId, state.captainId),
          viceCaptainId: withoutPlayer(playerId, state.viceCaptainId),
        }
      }),

    swapPlayers: (firstId, secondId) => set((state) => swapped(state, [firstId, secondId])),

    changeFormation: (swaps) => set((state) => swaps.reduce<Lineup>(swapped, state)),

    setCaptain: (playerId) =>
      set((state) => ({
        captainId: playerId,
        viceCaptainId: state.viceCaptainId === playerId ? state.captainId : state.viceCaptainId,
      })),

    setViceCaptain: (playerId) =>
      set((state) => ({
        viceCaptainId: playerId,
        captainId: state.captainId === playerId ? state.viceCaptainId : state.captainId,
      })),
  }))
}

/** The edited Plan as the body of an update request. */
export function toPlanUpdate(state: PlanContents): PlanUpdate {
  return {
    name: state.name,
    players: state.squad.map(({ player, place }) => ({ player_id: player.id, ...place })),
    captain_id: state.captainId,
    vice_captain_id: state.viceCaptainId,
    chip: state.chip,
  }
}
