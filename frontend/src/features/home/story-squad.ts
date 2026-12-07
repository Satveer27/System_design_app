import type { DifficultyFixture, DifficultyGrid } from '@/api/fixtures'
import type { PlayerSummary, Position, TopPlayers } from '@/api/players'
import { venue } from '@/lib/format'

export type StoryFixture = {
  opponent: DifficultyFixture['opponent']
  venue: string
  difficulty: number
}

export type StoryPlayer = {
  id: string
  /** FPL's code for the player's photo; 0 when there is none. */
  code: number
  name: string
  club: PlayerSummary['club']
  position: Position
  price: number
  points: number
  form: number
  ownership: number
  /** FPL's expected points for the next gameweek. */
  expected: number
  goals: number
  assists: number
  cleanSheets: number
  bonus: number
  availability: 'fit' | 'doubt' | 'out'
  /** "75%", "Doubt" or "Out". Empty for a fit player. */
  availabilityLabel: string
  fixtures: StoryFixture[]
}

/** The real squad the landing page tells its story with. */
export type StorySquad = {
  players: Record<string, StoryPlayer>
  squad: string[]
  starters: string[]
  captain: string
  /** Players outside the squad, offered as transfers. */
  market: string[]
  /** The five starters the hero opens on. */
  heroes: string[]
}

type Swap = { out: PlayerSummary; in: PlayerSummary }

const POSITIONS: Position[] = ['GK', 'DEF', 'MID', 'FWD']
const SQUAD_SIZE: Record<Position, number> = { GK: 2, DEF: 5, MID: 5, FWD: 3 }
const STARTERS: Record<Position, number> = { GK: 1, DEF: 3, MID: 4, FWD: 3 }
const MARKET_SIZE: Record<Position, number> = { GK: 0, DEF: 1, MID: 2, FWD: 1 }
const PLAYERS_IN_SQUAD = 15
const BUDGET_TENTHS = 1000
const CLUB_LIMIT = 3
const FIXTURES_SHOWN = 3

/** A price in tenths of £1m. */
function tenths(price: number): number {
  return Math.round(price * 10)
}

function cost(squad: PlayerSummary[]): number {
  return squad.reduce((total, player) => total + tenths(player.price), 0)
}

function expected(player: PlayerSummary): number {
  return player.fpl_expected_points_next ?? 0
}

function inPosition(players: PlayerSummary[], position: Position): PlayerSummary[] {
  return players.filter((player) => player.position === position)
}

function fromClub(players: PlayerSummary[], clubId: number): number {
  return players.filter((player) => player.club.id === clubId).length
}

/** The highest scorers that fill every position without breaking the club limit. */
function pickByPoints(candidates: PlayerSummary[]): PlayerSummary[] {
  const squad: PlayerSummary[] = []
  for (const player of candidates.toSorted((a, b) => b.total_points - a.total_points)) {
    const positionFull =
      inPosition(squad, player.position).length === SQUAD_SIZE[player.position]
    if (!positionFull && fromClub(squad, player.club.id) < CLUB_LIMIT) {
      squad.push(player)
    }
  }
  return squad
}

/** Every swap of a squad player for a cheaper spare in his position that keeps the club limit. */
function cheaperSwaps(squad: PlayerSummary[], spares: PlayerSummary[]): Swap[] {
  return squad.flatMap((out) => {
    const others = squad.filter((player) => player !== out)
    return spares
      .filter((spare) => spare.position === out.position && spare.price < out.price)
      .filter((spare) => fromClub(others, spare.club.id) < CLUB_LIMIT)
      .map((spare) => ({ out, in: spare }))
  })
}

function pointsLostPerPound(swap: Swap): number {
  return (swap.out.total_points - swap.in.total_points) / (swap.out.price - swap.in.price)
}

/** Swaps in cheaper players, giving up the fewest points per £ saved, until the squad fits the budget. */
function fitBudget(squad: PlayerSummary[], candidates: PlayerSummary[]): PlayerSummary[] {
  let fitted = squad
  while (cost(fitted) > BUDGET_TENTHS) {
    const spares = candidates.filter((candidate) => !fitted.includes(candidate))
    const swaps = cheaperSwaps(fitted, spares)
    if (swaps.length === 0) break
    const best = swaps.reduce((a, b) => (pointsLostPerPound(b) < pointsLostPerPound(a) ? b : a))
    fitted = fitted.map((player) => (player === best.out ? best.in : player))
  }
  return fitted
}

/** The players with the highest FPL expected points in each position, in a 3-4-3. */
function pickStarters(squad: PlayerSummary[]): PlayerSummary[] {
  return POSITIONS.flatMap((position) =>
    inPosition(squad, position)
      .toSorted((a, b) => expected(b) - expected(a))
      .slice(0, STARTERS[position]),
  )
}

function pickMarket(spares: PlayerSummary[]): PlayerSummary[] {
  return POSITIONS.flatMap((position) =>
    inPosition(spares, position).slice(0, MARKET_SIZE[position]),
  )
}

/** One of each line and a second midfielder, starting with the best midfielder. */
function pickHeroes(starters: PlayerSummary[]): PlayerSummary[] {
  const [goalkeeper] = inPosition(starters, 'GK')
  const [defender] = inPosition(starters, 'DEF')
  const [midfielder, secondMidfielder] = inPosition(starters, 'MID')
  const [forward] = inPosition(starters, 'FWD')
  return [midfielder, forward, defender, secondMidfielder, goalkeeper]
}

function availability(
  player: PlayerSummary,
): Pick<StoryPlayer, 'availability' | 'availabilityLabel'> {
  if (player.status === 'available') {
    return { availability: 'fit', availabilityLabel: '' }
  }
  if (player.status === 'doubtful') {
    const chance = player.chance_of_playing_next_round
    return { availability: 'doubt', availabilityLabel: chance === null ? 'Doubt' : `${chance}%` }
  }
  return { availability: 'out', availabilityLabel: 'Out' }
}

/** Each club's next fixtures, keyed by club ID. */
function nextFixtures(grid: DifficultyGrid): Map<number, StoryFixture[]> {
  return new Map(
    grid.clubs.map((row) => [
      row.club.id,
      row.cells
        .flatMap((cell) => cell.fixtures)
        .slice(0, FIXTURES_SHOWN)
        .map((fixture) => ({
          opponent: fixture.opponent,
          venue: venue(fixture.was_home),
          difficulty: fixture.difficulty,
        })),
    ]),
  )
}

function toStoryPlayer(player: PlayerSummary, fixtures: StoryFixture[]): StoryPlayer {
  return {
    id: String(player.id),
    code: player.code,
    name: player.web_name,
    club: player.club,
    position: player.position,
    price: player.price,
    points: player.total_points,
    form: player.form,
    ownership: player.ownership_pct,
    expected: expected(player),
    goals: player.goals_scored,
    assists: player.assists,
    cleanSheets: player.clean_sheets,
    bonus: player.bonus,
    ...availability(player),
    fixtures,
  }
}

function ids(players: PlayerSummary[]): string[] {
  return players.map((player) => String(player.id))
}

/**
 * A squad of 15 real players that passes FPL's rules where the top players allow it, with a
 * 3-4-3, a captain and four transfer options. Undefined when the top players cannot fill a squad.
 */
export function buildStorySquad(top: TopPlayers, grid: DifficultyGrid): StorySquad | undefined {
  const candidates = POSITIONS.flatMap((position) => top[position])
  const squad = fitBudget(pickByPoints(candidates), candidates)
  if (squad.length < PLAYERS_IN_SQUAD) return undefined

  const starters = pickStarters(squad)
  const captain = starters.reduce((a, b) => (expected(b) > expected(a) ? b : a))
  const market = pickMarket(candidates.filter((candidate) => !squad.includes(candidate)))
  const fixtures = nextFixtures(grid)
  const players = [...squad, ...market].map((player) =>
    toStoryPlayer(player, fixtures.get(player.club.id) ?? []),
  )

  return {
    players: Object.fromEntries(players.map((player) => [player.id, player])),
    squad: ids(squad),
    starters: ids(starters),
    captain: String(captain.id),
    market: ids(market),
    heroes: ids(pickHeroes(starters)),
  }
}
