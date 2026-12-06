import type {
  CheapBenchOption,
  InjuredPlayer,
  OutOfForm,
  PerformanceGap,
  StepUp,
} from '@/api/insights'
import { StatusIndicator } from '@/components/status-indicator'
import { formatSigned } from '@/lib/format'
import { PLAYER_STATUS } from '@/lib/status'

import type { PlayerRow } from './player-table'

const STEP_UP_UNIT: Record<StepUp['metric'], string> = {
  minutes: 'min',
  points: 'pts',
}

export function performanceRow(gap: PerformanceGap): PlayerRow {
  return {
    player: gap.player,
    value: formatSigned(gap.difference),
    detail: `${gap.goal_involvements} G+A, ${gap.expected_goal_involvements.toFixed(1)} xGI`,
  }
}

export function outOfFormRow(entry: OutOfForm): PlayerRow {
  return {
    player: entry.player,
    value: `${entry.points_in_window} pts`,
    detail: `${entry.ownership_pct.toFixed(1)}% owned`,
  }
}

export function stepUpRow(stepUp: StepUp): PlayerRow {
  return {
    key: `${stepUp.player.id}-${stepUp.metric}`,
    player: stepUp.player,
    value: `${formatSigned(stepUp.rise)} ${STEP_UP_UNIT[stepUp.metric]}`,
    detail: `${stepUp.season_average.toFixed(1)} to ${stepUp.recent_average.toFixed(1)} ${STEP_UP_UNIT[stepUp.metric]}`,
  }
}

export function cheapBenchRow(option: CheapBenchOption): PlayerRow {
  return {
    player: option.player,
    value: option.points_per_million.toFixed(1),
    detail: `${option.player.total_points} pts`,
  }
}

export function injuredRow(injured: InjuredPlayer): PlayerRow {
  const { status, label } = PLAYER_STATUS[injured.status]
  const chance = injured.chance_of_playing_next_round

  return {
    player: injured.player,
    value: <StatusIndicator status={status} label={label} />,
    detail: chance === null ? 'Chance not given' : `${chance}% to play`,
    note: injured.news || undefined,
  }
}
