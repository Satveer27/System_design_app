import type { PlayerSummary } from '@/api/players'
import { PlayerPortrait } from '@/components/player-portrait'
import { availabilityLabel, PLAYER_STATUSES } from '@/lib/player-status'
import { cn, FOCUS_RING } from '@/lib/utils'

/**
 * The width of a token and of an empty place: its share of the row, up to 84px in a container at
 * least 440px wide and up to 60px in a narrower one.
 */
export const TOKEN_WIDTH = 'w-full max-w-15 @min-[440px]:max-w-21'

const BADGE = 'absolute -top-1.5 left-7 rounded-full px-1 font-mono text-[9px] leading-[14px] font-medium text-on-light'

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

/** The token's name for assistive technology: name, club, position, any flag and FPL's expected points. */
function tokenLabel(player: TokenPlayer, expectedPoints = 'not available'): string {
  const parts = [player.web_name, player.club.short_name, player.position]
  if (player.status !== 'available') {
    parts.push(availabilityLabel(player.status, player.chance_of_playing_next_round))
  }
  return [...parts, `FPL expected points ${expectedPoints}`].join(', ')
}

type PitchTokenProps = {
  player: TokenPlayer
  selected: boolean
  /** Plays the pop of a player arriving. */
  arriving?: boolean
  onSelect: () => void
}

/** A player on the pitch or the bench: portrait, name and FPL's expected points, as a toggle button. */
export function PitchToken({ player, selected, arriving = false, onSelect }: PitchTokenProps) {
  const badge = availabilityBadge(player)
  const expectedPoints = player.fpl_expected_points_next?.toFixed(1)

  return (
    <button
      type="button"
      aria-pressed={selected}
      aria-label={tokenLabel(player, expectedPoints)}
      onClick={onSelect}
      className={cn(
        'flex flex-col items-center gap-1 rounded-lg transition-transform duration-150 hover:-translate-y-[3px] motion-reduce:transition-none motion-reduce:hover:translate-y-0',
        TOKEN_WIDTH,
        FOCUS_RING,
        arriving && 'animate-token-pop motion-reduce:animate-none',
      )}
    >
      <span className="relative">
        <PlayerPortrait
          code={player.code}
          name={player.web_name}
          position={player.position}
          size="md"
          className={cn(selected && 'ring-2 ring-foreground')}
        />
        {badge?.isOut && <span className="absolute inset-0 rounded-[6px] bg-bad/25" />}
        {badge && (
          <span className={cn(BADGE, badge.isOut ? 'bg-bad' : 'bg-warn')}>{badge.text}</span>
        )}
      </span>
      <span className="max-w-full truncate rounded-full bg-card/85 px-1.5 text-xs leading-5">
        {player.web_name}
      </span>
      <span className="font-mono text-[11px] leading-4 text-fpl tabular-nums">
        FPL {expectedPoints ?? '–'}
      </span>
    </button>
  )
}
