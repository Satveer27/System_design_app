import { useState } from 'react'
import { Link } from 'react-router'

import type { PlayerSummary, Position, TopBy, TopPlayers } from '@/api/players'
import { Tile } from '@/components/bento'
import { ClubCrest } from '@/components/club-crest'
import { LastUpdated } from '@/components/last-updated'
import { PlayerPortrait } from '@/components/player-portrait'
import { EmptyState, ErrorState } from '@/components/states'
import { StatusIndicator } from '@/components/status-indicator'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { formatPrice } from '@/lib/format'
import { availabilityLabel, PLAYER_STATUSES } from '@/lib/player-status'
import { cn } from '@/lib/utils'

import { type TopPlayersQuery, useTopPlayers } from './use-top-players'

const PLAYERS_SHOWN = 5

const POSITIONS: { code: Position; name: string }[] = [
  { code: 'GK', name: 'Goalkeepers' },
  { code: 'DEF', name: 'Defenders' },
  { code: 'MID', name: 'Midfielders' },
  { code: 'FWD', name: 'Forwards' },
]

const RANKINGS: Record<TopBy, { label: string; column: string; value: (player: PlayerSummary) => string }> = {
  total_points: {
    label: 'Total points',
    column: 'Pts',
    value: (player) => String(player.total_points),
  },
  form: { label: 'Form', column: 'Form', value: (player) => player.form.toFixed(1) },
}

const NUMBER = 'text-right font-mono text-[13px] tabular-nums'

function RankingChips({ by, onChange }: { by: TopBy; onChange: (by: TopBy) => void }) {
  return (
    <ToggleGroup
      type="single"
      variant="outline"
      size="sm"
      spacing={2}
      aria-label="Rank players by"
      value={by}
      onValueChange={(value) => {
        if (value === 'total_points' || value === 'form') {
          onChange(value)
        }
      }}
    >
      <ToggleGroupItem value="total_points" className="px-3">
        {RANKINGS.total_points.label}
      </ToggleGroupItem>
      <ToggleGroupItem value="form" className="px-3">
        {RANKINGS.form.label}
      </ToggleGroupItem>
    </ToggleGroup>
  )
}

function PlayerRow({ player, by }: { player: PlayerSummary; by: TopBy }) {
  const expected = player.fpl_expected_points_next

  return (
    <TableRow className="h-12 hover:bg-transparent">
      <TableCell className="w-full max-w-0 py-1 pl-0">
        <div className="flex items-center gap-3">
          <PlayerPortrait
            code={player.code}
            name={player.web_name}
            position={player.position}
            className="hidden @[17rem]:block"
          />
          <div className="min-w-0">
            <Link
              to={`/players/${player.id}`}
              className="block truncate font-medium underline-offset-4 hover:underline"
            >
              {player.web_name}
            </Link>
            <span className="flex items-center gap-2 font-mono text-[11px] text-muted-foreground">
              <ClubCrest club={player.club} crestClassName="size-3.5" />
              {player.status !== 'available' && (
                <StatusIndicator
                  status={PLAYER_STATUSES[player.status].status}
                  label={availabilityLabel(player.status, player.chance_of_playing_next_round)}
                />
              )}
            </span>
          </div>
        </div>
      </TableCell>
      <TableCell className={cn(NUMBER, 'text-muted-foreground')}>
        {formatPrice(player.price)}
      </TableCell>
      <TableCell className={cn(NUMBER, 'font-semibold')}>{RANKINGS[by].value(player)}</TableCell>
      <TableCell className={cn(NUMBER, 'pr-0 text-fpl')}>
        {expected === null ? <span aria-label="Not available">–</span> : expected.toFixed(1)}
      </TableCell>
    </TableRow>
  )
}

type PositionTableProps = { name: string; players: PlayerSummary[]; by: TopBy }

function PositionTable({ name, players, by }: PositionTableProps) {
  return (
    <div className="@container">
      <Table>
        <TableCaption className="sr-only">
          {name} ranked by {RANKINGS[by].label.toLowerCase()}
        </TableCaption>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-0">{name}</TableHead>
            <TableHead className="text-right">Price</TableHead>
            <TableHead className="text-right">{RANKINGS[by].column}</TableHead>
            <TableHead className="pr-0 text-right text-fpl">
              <abbr title="FPL's expected points for the next gameweek" className="no-underline">
                FPL
              </abbr>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {players.map((player) => (
            <PlayerRow key={player.id} player={player} by={by} />
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

type PositionTablesProps = { top: TopPlayers; by: TopBy; stale: boolean }

function PositionTables({ top, by, stale }: PositionTablesProps) {
  return (
    <>
      <Tile
        aria-label="Top players in each position"
        className={cn(
          'grid gap-x-8 gap-y-6 p-4 transition-opacity duration-200 sm:grid-cols-2 sm:p-6',
          stale && 'opacity-60',
        )}
      >
        {POSITIONS.map((position) => (
          <PositionTable
            key={position.code}
            name={position.name}
            players={top[position.code].slice(0, PLAYERS_SHOWN)}
            by={by}
          />
        ))}
      </Tile>
      <div className="flex flex-wrap justify-between gap-x-6 gap-y-1">
        <p className="text-xs text-muted-foreground">
          <span className="text-fpl">FPL</span> is FPL&apos;s own expected points for the next
          gameweek.
        </p>
        <LastUpdated at={top.data_updated_at} />
      </div>
    </>
  )
}

function hasPlayers(top: TopPlayers): boolean {
  return POSITIONS.some((position) => top[position.code].length > 0)
}

type TablesOrStateProps = { query: TopPlayersQuery; by: TopBy }

/** Exactly one of: the tables, the empty state, the loading skeleton or the error. */
function TablesOrState({ query, by }: TablesOrStateProps) {
  if (query.data && hasPlayers(query.data)) {
    return <PositionTables top={query.data} by={by} stale={query.isPlaceholderData} />
  }
  if (query.data) {
    return (
      <EmptyState
        message="No players are stored yet."
        action={
          <Button variant="secondary" onClick={() => void query.refetch()}>
            Check again
          </Button>
        }
      />
    )
  }
  if (query.isPending) {
    return (
      <Skeleton role="status" aria-label="Loading top players" className="h-[620px] rounded-3xl" />
    )
  }
  return (
    <ErrorState
      message={`Top players could not be loaded (${query.error.message}).`}
      onRetry={() => void query.refetch()}
    />
  )
}

/** The five best players in each position, ranked by total points or form. */
export function TopPlayersPanel({ className }: { className?: string }) {
  const [by, setBy] = useState<TopBy>('total_points')
  const query = useTopPlayers(by)

  return (
    <section aria-labelledby="top-players-heading" className={cn('flex flex-col gap-4', className)}>
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <h3 id="top-players-heading" className="text-xl font-semibold tracking-[-0.03em]">
          Top players
        </h3>
        <RankingChips by={by} onChange={setBy} />
      </div>
      <TablesOrState query={query} by={by} />
    </section>
  )
}
