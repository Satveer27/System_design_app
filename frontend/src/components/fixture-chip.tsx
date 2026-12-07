import { ClubCrest, type CrestClub } from '@/components/club-crest'
import { venue } from '@/lib/format'
import type { CrestSurface } from '@/lib/images'
import { cn } from '@/lib/utils'

/** Background and text colour for each FPL difficulty rating. */
export const DIFFICULTY_STYLES: Record<number, string> = {
  1: 'bg-difficulty-1 text-on-light',
  2: 'bg-difficulty-2 text-on-light',
  3: 'bg-difficulty-3 text-on-light',
  4: 'bg-difficulty-4 text-foreground',
  5: 'bg-difficulty-5 text-foreground',
}

const DARKEST_LIGHT_DIFFICULTY = 3

/** The surface a crest sits on when its background is the difficulty's colour. */
export function difficultySurface(difficulty: number): CrestSurface {
  return difficulty <= DARKEST_LIGHT_DIFFICULTY ? 'light' : 'dark'
}

const CHIP =
  'inline-flex h-6 items-center gap-1 rounded-md px-2 font-mono text-[10px] whitespace-nowrap'

type FixtureChipProps = { opponent: CrestClub; wasHome: boolean; difficulty: number }

/** One fixture, coloured by FPL's difficulty rating: the opponent's crest and "CHE H". */
export function FixtureChip({ opponent, wasHome, difficulty }: FixtureChipProps) {
  return (
    <span className={cn(CHIP, DIFFICULTY_STYLES[difficulty])}>
      <ClubCrest
        club={opponent}
        surface={difficultySurface(difficulty)}
        className="gap-1"
        crestClassName="size-3"
      />
      {venue(wasHome)}
      <span className="sr-only">, difficulty {difficulty} of 5</span>
    </span>
  )
}

/** A gameweek with no fixture. */
export function BlankChip() {
  return (
    <span className={cn(CHIP, 'border border-dashed text-muted-foreground')}>No fixture</span>
  )
}
