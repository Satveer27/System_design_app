import { useState } from 'react'
import { Link } from 'react-router'

import { ApiError, failureReason } from '@/api/client'
import type { DifficultyGrid as DifficultyGridData } from '@/api/fixtures'
import { PageContainer } from '@/components/app-shell'
import { Tile } from '@/components/bento'
import { DIFFICULTY_STYLES } from '@/components/fixture-chip'
import { LastUpdated } from '@/components/last-updated'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { cn } from '@/lib/utils'

import { DifficultyGrid } from './difficulty-grid'
import { byEasiestRun } from './fixture-run'
import { useDifficultyGrid } from './use-difficulty-grid'

type ClubOrder = 'club' | 'easiest'

const SKELETON_ROWS = 20
const DIFFICULTIES = [1, 2, 3, 4, 5]

function gameweekRange(gameweeks: number[]): string {
  const first = gameweeks[0]
  const last = gameweeks.at(-1)
  return first === last ? `Gameweek ${first}.` : `Gameweeks ${first} to ${last}.`
}

function PageHeader({ grid }: { grid?: DifficultyGridData }) {
  return (
    <header className="flex flex-col gap-2">
      <title>Fixture difficulty · FPL Analytics</title>
      <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
        Fixture difficulty.{' '}
        {grid && <span className="text-subtle">{gameweekRange(grid.gameweeks)}</span>}
      </h1>
      {grid && <LastUpdated at={grid.data_updated_at} />}
    </header>
  )
}

function GridSkeleton() {
  return (
    <Tile
      role="status"
      aria-label="Loading fixture difficulty"
      className="flex flex-col gap-1 p-4"
    >
      {Array.from({ length: SKELETON_ROWS }, (_, index) => (
        <Skeleton key={index} className="h-10 rounded-md" />
      ))}
    </Tile>
  )
}

function NoGameweeksLeft() {
  return (
    <EmptyState
      message="There are no gameweeks left this season."
      action={
        <Button asChild variant="secondary">
          <Link to="/clubs">See the league table</Link>
        </Button>
      }
    />
  )
}

type OrderChipsProps = { order: ClubOrder; onChange: (order: ClubOrder) => void }

function OrderChips({ order, onChange }: OrderChipsProps) {
  return (
    <ToggleGroup
      type="single"
      variant="outline"
      size="sm"
      spacing={2}
      aria-label="Order of the clubs"
      value={order}
      onValueChange={(value) => {
        if (value === 'club' || value === 'easiest') {
          onChange(value)
        }
      }}
    >
      <ToggleGroupItem value="club">Club A to Z</ToggleGroupItem>
      <ToggleGroupItem value="easiest">Easiest run</ToggleGroupItem>
    </ToggleGroup>
  )
}

function DifficultyKey() {
  return (
    <p className="flex items-center gap-1 text-xs text-muted-foreground">
      <span className="mr-1">Easier</span>
      {DIFFICULTIES.map((difficulty) => (
        <span
          key={difficulty}
          className={cn(
            'inline-flex size-6 items-center justify-center rounded-md font-mono font-semibold',
            DIFFICULTY_STYLES[difficulty],
          )}
        >
          {difficulty}
        </span>
      ))}
      <span className="ml-1">Harder</span>
    </p>
  )
}

function GridSection({ grid }: { grid: DifficultyGridData }) {
  const [order, setOrder] = useState<ClubOrder>('club')
  const clubs = order === 'easiest' ? byEasiestRun(grid.clubs) : grid.clubs

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <OrderChips order={order} onChange={setOrder} />
        <DifficultyKey />
      </div>
      <Tile className="p-4">
        <DifficultyGrid key={order} gameweeks={grid.gameweeks} clubs={clubs} />
      </Tile>
      <p className="max-w-prose text-xs text-muted-foreground">
        Difficulty is FPL&apos;s rating of each fixture, from 1 (easiest) to 5 (hardest). H is
        home, A is away. Two fixtures in one gameweek are a double, and a gameweek with no fixture
        is marked Blank. Ease adds 6 minus the difficulty for every fixture, so a double counts
        twice and a blank adds nothing. Higher is easier.
      </p>
    </>
  )
}

type GridQuery = ReturnType<typeof useDifficultyGrid>

/** Exactly one of: the grid, the loading skeleton or the error. A failed refetch keeps the grid. */
function GridOrState({ query }: { query: GridQuery }) {
  if (query.data) {
    return <GridSection grid={query.data} />
  }
  if (query.isPending) {
    return <GridSkeleton />
  }
  return (
    <ErrorState
      message={`Fixture difficulty could not be loaded. ${failureReason(query.error)}`}
      onRetry={() => void query.refetch()}
    />
  )
}

export function FixturesPage() {
  const query = useDifficultyGrid()
  const seasonIsOver = query.error instanceof ApiError && query.error.status === 404

  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <PageHeader grid={seasonIsOver ? undefined : query.data} />
      {seasonIsOver ? <NoGameweeksLeft /> : <GridOrState query={query} />}
    </PageContainer>
  )
}
