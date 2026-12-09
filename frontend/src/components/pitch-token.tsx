import type { ComponentProps } from 'react'

import type { PlayerSummary } from '@/api/players'
import { PlayerPortrait } from '@/components/player-portrait'
import { availabilityLabel, PLAYER_STATUSES } from '@/lib/player-status'
import { cn, FOCUS_RING } from '@/lib/utils'

/**
 * The column of a token and of an empty place, and its width: its share of the row, up to 84px,
 * or up to 60px in a window under 900px.
 */
export const TOKEN_SHAPE =
  'flex w-full max-w-21 flex-col items-center gap-1 max-[900px]:max-w-15'
/** The dashed outline of an empty place, the size of a token's shirt. */
export const PLACE_OUTLINE = 'h-[55px] w-10 rounded-[6px] border border-dashed border-foreground/25'
/** The word under an empty place. */
export const PLACE_LABEL = 'text-xs leading-5 text-muted-foreground'
/** A token's rounded corners and its 3px lift under the pointer. */
export const TOKEN_LIFT =
  'rounded-lg transition-transform duration-150 hover:-translate-y-[3px] motion-reduce:transition-none motion-reduce:hover:translate-y-0'

const BADGE =
  'absolute -top-1.5 rounded-full px-1 font-mono text-[10px] leading-[14px] font-medium text-on-light'

/** The armband a player wears, with the letter shown on his portrait. */
const ARMBANDS = { captain: 'C', 'vice-captain': 'V' }

export type Armband = keyof typeof ARMBANDS

/** What a token shows of a player. */
export type TokenPlayer = Pick<
  PlayerSummary,
  | 'code'
  | 'web_name'
  | 'position'
  | 'status'
  | 'chance_of_playing_next_round'
  | 'fpl_expected_points_next'
> & { club: { short_name: string } }

type Badge = { text: string; isOut: boolean }

/** The badge of a player who is not available: his chance of playing, or "Out". */
function availabilityBadge(player: TokenPlayer): Badge | null {
  const { status } = PLAYER_STATUSES[player.status]
  if (status === 'warn') {
    const chance = player.chance_of_playing_next_round
    return { text: chance === null ? 'Doubt' : `${chance}%`, isOut: false }
  }
  return status === 'bad' ? { text: 'Out', isOut: true } : null
}

function expectedPoints(player: TokenPlayer): string | undefined {
  return player.fpl_expected_points_next?.toFixed(1)
}

/**
 * The token's name for assistive technology: name, club, position, any armband, any flag and
 * FPL's expected points.
 */
export function tokenLabel(player: TokenPlayer, armband?: Armband): string {
  const parts = [player.web_name, player.club.short_name, player.position]
  if (armband) {
    parts.push(armband)
  }
  if (player.status !== 'available') {
    parts.push(availabilityLabel(player.status, player.chance_of_playing_next_round))
  }
  return [...parts, `FPL expected points ${expectedPoints(player) ?? 'not available'}`].join(', ')
}

type TokenFaceProps = {
  player: TokenPlayer
  armband?: Armband
  portraitClassName?: string
  /** Lets a long name wrap onto a second line in place of being cut off. */
  wrapName?: boolean
}

/** What a token shows: the portrait with its badges, the name and FPL's expected points. */
export function TokenFace({ player, armband, portraitClassName, wrapName }: TokenFaceProps) {
  const badge = availabilityBadge(player)

  return (
    <>
      <span className="relative">
        <PlayerPortrait
          code={player.code}
          position={player.position}
          size="md"
          className={portraitClassName}
        />
        {badge?.isOut && <span className="absolute inset-0 rounded-[6px] bg-bad/25" />}
        {armband && <span className={cn(BADGE, 'right-7 bg-foreground')}>{ARMBANDS[armband]}</span>}
        {badge && (
          <span className={cn(BADGE, 'left-7', badge.isOut ? 'bg-bad' : 'bg-warn')}>
            {badge.text}
          </span>
        )}
      </span>
      <span
        className={cn(
          'max-w-full rounded-full bg-card/85 px-1.5 text-xs leading-5',
          wrapName ? 'text-center break-normal' : 'truncate',
        )}
      >
        {player.web_name}
      </span>
      <span className="font-mono text-[11px] leading-4 text-fpl tabular-nums">
        FPL {expectedPoints(player) ?? '–'}
      </span>
    </>
  )
}

type PitchTokenProps = Omit<ComponentProps<'button'>, 'onSelect'> & {
  player: TokenPlayer
  selected: boolean
  armband?: Armband
  /** Plays the pop of a player arriving. */
  arriving?: boolean
  onSelect: () => void
}

/** A player on the pitch or the bench as a toggle button. Other props go to the button. */
export function PitchToken({
  player,
  selected,
  armband,
  arriving = false,
  onSelect,
  className,
  ...buttonProps
}: PitchTokenProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      aria-label={tokenLabel(player, armband)}
      onClick={onSelect}
      className={cn(
        TOKEN_LIFT,
        TOKEN_SHAPE,
        FOCUS_RING,
        arriving && 'animate-token-pop motion-reduce:animate-none',
        className,
      )}
      {...buttonProps}
    >
      <TokenFace
        player={player}
        armband={armband}
        portraitClassName={cn(selected && 'ring-2 ring-foreground')}
      />
    </button>
  )
}
