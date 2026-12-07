import { Bar, CartesianGrid, ComposedChart, LabelList, Line, XAxis, YAxis } from 'recharts'

import type { PlayerMatch } from '@/api/players'
import { ClubCrest } from '@/components/club-crest'
import { ChartContainer, ChartTooltip, type ChartConfig } from '@/components/ui/chart'
import { plural, venue } from '@/lib/format'

import { type GameweekRow, isBlank, isDouble } from './gameweek-rows'

const chartConfig = {
  points: { label: 'Points', color: 'var(--text)' },
  bps: { label: 'BPS', color: 'var(--text-subtle)' },
  blank: { label: 'Blank gameweek', color: 'var(--surface-2)' },
} satisfies ChartConfig

const AXIS_TICK = { fontSize: 10, fontFamily: 'var(--font-mono)' }
const POINTS_TICK_STEP = 4

/** Bars of points per gameweek, one stacked part per fixture, with the BPS as a line. */
export function PointsChart({ rows }: { rows: GameweekRow[] }) {
  const fixtureSlots = Math.max(...rows.map((row) => row.matches.length))
  const top = roundUpToTick(Math.max(0, ...rows.map((row) => row.points)) + 1)
  const bottom = -roundUpToTick(-Math.min(...rows.map(negativePoints)))
  const ticks = Array.from(
    { length: (top - bottom) / POINTS_TICK_STEP + 1 },
    (_, index) => bottom + index * POINTS_TICK_STEP,
  )

  return (
    <ChartContainer
      config={chartConfig}
      className="aspect-auto h-64 w-full min-[900px]:h-72 [&_.recharts-surface:focus-visible]:[outline:2px_solid_var(--link)] [&_.recharts-surface:focus-visible]:outline-offset-3"
    >
      <ComposedChart data={rows} stackOffset="sign" margin={{ top: 16, right: 0, left: 0 }}>
        <CartesianGrid vertical={false} />
        <XAxis
          dataKey="gameweek"
          tickLine={false}
          axisLine={false}
          tick={AXIS_TICK}
          interval="preserveStartEnd"
          minTickGap={8}
        />
        <YAxis
          yAxisId="points"
          domain={[bottom, top]}
          allowDataOverflow
          ticks={ticks}
          tickLine={false}
          axisLine={false}
          tick={AXIS_TICK}
          width={28}
        />
        <YAxis
          yAxisId="bps"
          orientation="right"
          allowDecimals={false}
          tickLine={false}
          axisLine={false}
          tick={AXIS_TICK}
          width={28}
        />
        <ChartTooltip content={GameweekTooltip} />
        <Bar
          yAxisId="points"
          stackId="points"
          dataKey={(row: GameweekRow) => (isBlank(row) ? top : null)}
          fill="var(--color-blank)"
          stroke="var(--border)"
          strokeDasharray="3 3"
          isAnimationActive={false}
        />
        {Array.from({ length: fixtureSlots }, (_, slot) => (
          <Bar
            key={slot}
            yAxisId="points"
            stackId="points"
            dataKey={(row: GameweekRow) => row.matches[slot]?.total_points ?? null}
            fill="var(--color-points)"
            stroke="var(--surface)"
            strokeWidth={2}
            isAnimationActive={false}
          >
            {slot === fixtureSlots - 1 && (
              <LabelList
                position="top"
                valueAccessor={(entry: { payload: GameweekRow }) =>
                  isDouble(entry.payload) ? `×${entry.payload.matches.length}` : ''
                }
                className="fill-foreground font-mono text-[10px]"
              />
            )}
          </Bar>
        ))}
        <Line
          yAxisId="bps"
          dataKey={(row: GameweekRow) => (isBlank(row) ? null : row.bps)}
          stroke="var(--color-bps)"
          strokeWidth={1.5}
          dot={{ r: 2, fill: 'var(--color-bps)', strokeWidth: 0 }}
          activeDot={{ r: 3 }}
          isAnimationActive={false}
        />
      </ComposedChart>
    </ChartContainer>
  )
}

function roundUpToTick(value: number): number {
  return Math.ceil(value / POINTS_TICK_STEP) * POINTS_TICK_STEP
}

function negativePoints(row: GameweekRow): number {
  return row.matches.reduce((total, match) => total + Math.min(0, match.total_points), 0)
}

type TooltipProps = { active?: boolean; payload?: ReadonlyArray<{ payload?: GameweekRow }> }

function GameweekTooltip({ active, payload }: TooltipProps) {
  const row = payload?.[0]?.payload
  if (!active || !row) {
    return null
  }

  return (
    <div className="grid min-w-44 gap-2 rounded-2xl border border-border-strong bg-popover px-3 py-2.5 text-xs shadow-(--shadow-float)">
      <p className="font-medium">
        Gameweek {row.gameweek}
        {isDouble(row) && <span className="text-muted-foreground">, double</span>}
      </p>
      {isBlank(row) ? (
        <p className="text-muted-foreground">Blank gameweek, no fixture.</p>
      ) : (
        row.matches.map((match) => <TooltipMatch key={match.fixture_id} match={match} />)
      )}
    </div>
  )
}

function TooltipMatch({ match }: { match: PlayerMatch }) {
  return (
    <div className="grid grid-cols-[1fr_auto] gap-x-4">
      <span>
        <ClubCrest club={match.opponent} crestClassName="size-3.5" /> ({venue(match.was_home)})
      </span>
      <span className="text-right font-mono tabular-nums">{plural(match.total_points, 'pt')}</span>
      <span className="col-span-2 font-mono text-muted-foreground tabular-nums">
        {match.minutes} min · {match.bps} BPS
      </span>
    </div>
  )
}
