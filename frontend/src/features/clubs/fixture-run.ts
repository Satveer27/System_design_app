import type { ClubDifficulty } from '@/api/fixtures'

const HARDEST_DIFFICULTY = 5

/** A club's ease over its run: every fixture adds 6 minus its difficulty, a blank adds nothing. */
export function runEase(club: ClubDifficulty): number {
  return club.cells
    .flatMap((cell) => cell.fixtures)
    .reduce((ease, fixture) => ease + HARDEST_DIFFICULTY + 1 - fixture.difficulty, 0)
}

/** The clubs with the easiest run first. Clubs level on ease keep their order. */
export function byEasiestRun(clubs: ClubDifficulty[]): ClubDifficulty[] {
  return clubs.toSorted((a, b) => runEase(b) - runEase(a))
}
