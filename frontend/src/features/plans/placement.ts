import type { Position } from '@/api/players'
import { POSITIONS } from '@/lib/positions'
import type { Place, SquadMember } from '@/stores/plan-store'

export const SQUAD_SIZE = 15
export const BENCH_ORDERS = [1, 2, 3, 4]

const STARTERS = 11
const MIN_STARTERS: Record<Position, number> = { GK: 1, DEF: 3, MID: 2, FWD: 1 }
const MAX_STARTERS: Record<Position, number> = { GK: 1, DEF: 5, MID: 5, FWD: 3 }

/**
 * True when a new player of the position can start: his position is under its maximum, and the
 * eleven keeps a place for every position still under its minimum.
 */
function fitsStartingEleven(squad: SquadMember[], position: Position): boolean {
  const starters = squad.filter((member) => member.place.slot === 'pitch')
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
    return { slot: 'pitch', bench_order: null }
  }
  const taken = new Set(squad.map((member) => member.place.bench_order))
  const order = BENCH_ORDERS.find((benchOrder) => !taken.has(benchOrder))
  return order === undefined ? null : { slot: 'bench', bench_order: order }
}
