import type { PlayerDetail } from '@/api/players'
import { Metric, Tile } from '@/components/bento'
import { StatCell } from '@/components/stat-cell'
import { formatPrice } from '@/lib/format'

export function SeasonPanel({ player }: { player: PlayerDetail }) {
  const { season } = player

  return (
    <Tile title="This season" className="min-[900px]:col-span-8">
      <Metric value={player.total_points} label="Total points" />
      <div className="mt-6 grid grid-cols-3 gap-2 sm:grid-cols-5">
        <StatCell label="Minutes" value={season.minutes} />
        <StatCell label="Goals" value={season.goals} />
        <StatCell label="Assists" value={season.assists} />
        <StatCell label="Clean sheets" value={season.clean_sheets} />
        <StatCell label="Saves" value={season.saves} />
        <StatCell label="Bonus" value={season.bonus} />
        <StatCell label="BPS" value={season.bps} />
        <StatCell label="xG" value={season.expected_goals.toFixed(2)} />
        <StatCell label="xA" value={season.expected_assists.toFixed(2)} />
      </div>
    </Tile>
  )
}

export function RightNowPanel({ player }: { player: PlayerDetail }) {
  const fplPoints = player.fpl_expected_points_next

  return (
    <Tile title="Right now" className="min-[900px]:col-span-4">
      <div className="grid grid-cols-2 gap-2 min-[900px]:grid-cols-1">
        <StatCell label="Price" value={formatPrice(player.price)} />
        <StatCell label="Form" value={player.form.toFixed(1)} />
        <StatCell label="Selected by" value={`${player.ownership_pct.toFixed(1)}%`} />
        <StatCell
          label="FPL, next gameweek"
          value={fplPoints === null ? 'None' : `${fplPoints.toFixed(1)} pts`}
          fpl
        />
      </div>
    </Tile>
  )
}
