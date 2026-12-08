import type { Position } from '@/api/players'
import type { SquadMember, Swap } from '@/stores/plan-store'

import { isStarter, MAX_STARTERS, MIN_STARTERS, STARTERS } from './placement'

const OUTFIELD = ['DEF', 'MID', 'FWD'] as const satisfies Position[]
const OUTFIELD_STARTERS = STARTERS - MAX_STARTERS.GK

type Outfield = (typeof OUTFIELD)[number]

/** The number of starting defenders, midfielders and forwards. */
export type Formation = Record<Outfield, number>

/** Every number of starters the position may have, from its minimum to its maximum. */
function allowedCounts(position: Outfield): number[] {
  const length = MAX_STARTERS[position] - MIN_STARTERS[position] + 1
  return Array.from({ length }, (_, index) => MIN_STARTERS[position] + index)
}

/** Every formation the starting eleven may take, from 3-4-3 to 5-4-1. */
export const FORMATIONS: Formation[] = allowedCounts('DEF').flatMap((DEF) =>
  allowedCounts('MID')
    .map((MID) => ({ DEF, MID, FWD: OUTFIELD_STARTERS - DEF - MID }))
    .filter(({ FWD }) => allowedCounts('FWD').includes(FWD)),
)

/** The formation as it is written: defenders, midfielders, forwards. */
export function formationName(formation: Formation): string {
  return OUTFIELD.map((position) => formation[position]).join('-')
}

function ofPosition(squad: SquadMember[], position: Outfield): SquadMember[] {
  return squad.filter((member) => member.player.position === position)
}

/** The formation the starters make, whether or not the rules allow it. */
export function formationOf(squad: SquadMember[]): Formation {
  const starters = squad.filter(isStarter)
  const count = (position: Outfield) => ofPosition(starters, position).length
  return { DEF: count('DEF'), MID: count('MID'), FWD: count('FWD') }
}

function expectedPoints(member: SquadMember): number {
  return member.player.fpl_expected_points_next ?? 0
}

/**
 * The swaps that turn the starting eleven into the formation. A position with too many starters
 * benches those with the lowest FPL expected points; a position with too few brings on its first
 * players in bench order. Null when the bench lacks those players, or when the players going off
 * and coming on do not pair up.
 */
export function formationSwaps(squad: SquadMember[], formation: Formation): Swap[] | null {
  const goingOff: number[] = []
  const comingOn: number[] = []

  for (const position of OUTFIELD) {
    const players = ofPosition(squad, position)
    const starters = players.filter(isStarter).sort((a, b) => expectedPoints(a) - expectedPoints(b))
    const bench = players
      .filter((member) => !isStarter(member))
      .sort((a, b) => (a.place.bench_order ?? 0) - (b.place.bench_order ?? 0))
    const surplus = starters.length - formation[position]
    if (-surplus > bench.length) {
      return null
    }
    goingOff.push(...starters.slice(0, Math.max(0, surplus)).map(({ player }) => player.id))
    comingOn.push(...bench.slice(0, Math.max(0, -surplus)).map(({ player }) => player.id))
  }
  if (goingOff.length !== comingOn.length) {
    return null
  }
  return goingOff.map((playerId, index) => [playerId, comingOn[index]])
}
