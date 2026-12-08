import { createStore } from 'zustand'

import type { Plan, PlanPlayer, PlanUpdate } from '@/api/plans'
import type { PlayerSummary } from '@/api/players'

/** Where a player sits in a Plan: the starting eleven, or the bench with his order on it. */
export type Place = Pick<PlanPlayer, 'slot' | 'bench_order'>

export type SquadMember = { player: PlayerSummary; place: Place }

type PlanContents = {
  name: string
  squad: SquadMember[]
  captainId: number | null
  viceCaptainId: number | null
  chip: Plan['chip']
}

type PlanActions = {
  addPlayer: (player: PlayerSummary, place: Place) => void
  /** Removes the player, and the captaincy or vice-captaincy he holds. */
  removePlayer: (playerId: number) => void
}

type PlanState = PlanContents & PlanActions

function withoutPlayer(playerId: number, heldBy: number | null): number | null {
  return heldBy === playerId ? null : heldBy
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
