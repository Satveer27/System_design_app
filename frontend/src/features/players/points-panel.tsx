import type { ReactNode } from 'react'

import { Tile } from '@/components/bento'
import { cn, FOCUS_RING } from '@/lib/utils'

import type { GameweekRow } from './gameweek-rows'
import { MATCH_TABLE_ID } from './match-table'
import { PointsChart } from './points-chart'

export function PointsPanel({ rows }: { rows: GameweekRow[] }) {
  return (
    <Tile title="Points per gameweek">
      {rows.length === 0 ? (
        <p className="text-muted-foreground">No matches yet this season.</p>
      ) : (
        <figure className="flex flex-col gap-4">
          <ChartKey />
          <PointsChart rows={rows} />
          <figcaption className="text-xs text-muted-foreground">
            Points on the left axis, bonus points score (BPS) on the right.{' '}
            <a
              href={`#${MATCH_TABLE_ID}`}
              className={cn('rounded-sm text-link underline-offset-4 hover:underline', FOCUS_RING)}
            >
              Every number is in the table below.
            </a>
          </figcaption>
        </figure>
      )}
    </Tile>
  )
}

function ChartKey() {
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted-foreground">
      <KeyItem marker={<span className="size-2.5 rounded-[2px] bg-foreground" />}>Points</KeyItem>
      <KeyItem marker={<span className="h-0.5 w-3 bg-subtle" />}>BPS</KeyItem>
      <KeyItem marker={<span className="font-mono text-[10px] text-foreground">×2</span>}>
        Double gameweek, one part per fixture
      </KeyItem>
      <KeyItem
        marker={<span className="size-2.5 rounded-[2px] border border-dashed bg-surface-2" />}
      >
        Blank gameweek
      </KeyItem>
    </ul>
  )
}

function KeyItem({ marker, children }: { marker: ReactNode; children: ReactNode }) {
  return (
    <li className="flex items-center gap-1.5">
      <span aria-hidden className="flex w-3.5 justify-center">
        {marker}
      </span>
      {children}
    </li>
  )
}
