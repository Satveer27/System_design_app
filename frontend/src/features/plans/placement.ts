import type { Position } from '@/api/players'
import { POSITIONS } from '@/lib/positions'
import type { Place, SquadMember } from '@/stores/plan-store'

export const SQUAD_SIZE = 15
export const BENCH_ORDERS = [1, 2, 3, 4]
export const PITCH: Place = { slot: 'pitch', bench_order: null }

export const STARTERS = 11
export const MIN_STARTERS: Record<Position, number> = { GK: 1, DEF: 3, MID: 2, FWD: 1 }
export const MAX_STARTERS: Record<Position, number> = { GK: 1, DEF: 5, MID: 5, FWD: 3 }

export function isStarter(member: SquadMember): boolean {
  return member.place.slot === 'pitch'
}

/**
 * True when a new player of the position can start: his position is under its maximum, and the
 * eleven keeps a place for every position still under its minimum.
 */
function fitsStartingEleven(squad: SquadMember[], position: Position): boolean {
  const starters = squad.filter(isStarter)
  const startersWithHim = (code: Position) =>
    starters.filter((member) => member.player.position === code).length +
    (code === position ? 1 : 0)

  if (startersWithHim(position) > MAX_STARTERS[position]) {
    return false
  }
  const placesStillNeeded = POSITIONS.reduce(
    (total, { code }) => total + Math.max(0, MIN_STARTERS[code] - startersWithHim(code)),
    0,
  )
  return starters.length + 1 + placesStillNeeded <= STARTERS
}

/**
 * The place a new player of the position takes: the starting eleven when he fits it, else the
 * first free bench place. Null when neither has room.
 */
export function freePlace(squad: SquadMember[], position: Position): Place | null {
  if (fitsStartingEleven(squad, position)) {
    return PITCH
  }
  const taken = new Set(squad.map((member) => member.place.bench_order))
  const order = BENCH_ORDERS.find((benchOrder) => !taken.has(benchOrder))
  return order === undefined ? null : { slot: 'bench', bench_order: order }
}

/** True when the player is on the bench and the starting eleven is short of eleven players. */
export function canStartWithoutSwap(squad: SquadMember[], playerId: number): boolean {
  const member = squad.find(({ player }) => player.id === playerId)
  return (
    member !== undefined && !isStarter(member) && squad.filter(isStarter).length < STARTERS
  )
}

/** True when the two players exchanging places changes the Plan, which two starters do not. */
export function swapChangesPlan(squad: SquadMember[], firstId: number, secondId: number): boolean {
  const pair = squad.filter(({ player }) => player.id === firstId || player.id === secondId)
  return pair.length === 2 && !pair.every(isStarter)
}
