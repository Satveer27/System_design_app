import type { PlayerDetail, PlayerMatch } from '@/api/players'
import { Tile } from '@/components/bento'
import { ClubCrest } from '@/components/club-crest'
import { plural, venue } from '@/lib/format'

export function BestWorstPanel({ player }: { player: PlayerDetail }) {
  return (
    <Tile title="Best and worst match" className="min-[900px]:col-span-5">
      {player.best_match && player.worst_match ? (
        <div className="grid gap-2">
          <MatchSummary label="Best" match={player.best_match} />
          <MatchSummary label="Worst" match={player.worst_match} />
        </div>
      ) : (
        <p className="text-muted-foreground">No minutes played yet this season.</p>
      )}
    </Tile>
  )
}

function MatchSummary({ label, match }: { label: string; match: PlayerMatch }) {
  return (
    <div className="flex items-center gap-4 rounded-2xl bg-surface-2 p-4">
      <div className="w-16 shrink-0">
        <div className="text-xs text-muted-foreground">{label}</div>
        <div className="font-mono text-3xl font-semibold tracking-[-0.05em] tabular-nums">
          {match.total_points}
        </div>
        <div className="font-mono text-[11px] text-muted-foreground">points</div>
      </div>
      <div className="min-w-0">
        <p>
          Gameweek {match.gameweek}, <ClubCrest club={match.opponent} /> ({venue(match.was_home)})
        </p>
        <p className="mt-1 flex flex-wrap gap-x-3 font-mono text-xs text-muted-foreground tabular-nums">
          <span>{plural(match.goals, 'goal')}</span>
          <span>{plural(match.assists, 'assist')}</span>
          <span>{match.bps} BPS</span>
          <span>{match.minutes} min</span>
        </p>
      </div>
    </div>
  )
}
