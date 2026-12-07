import type { PlayerSummary, TopBy, TopPlayers as TopPlayersData } from '@/api/players'
import { Tile } from '@/components/bento'
import { ErrorState } from '@/components/states'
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
import { hasPlayers, RankingChips, RANKINGS } from '@/features/home/top-players-panel'
import { type TopPlayersQuery, useTopPlayers } from '@/features/home/use-top-players'
import { POSITIONS } from '@/lib/positions'
import { cn } from '@/lib/utils'

import { PlayerIdentity } from './player-identity'

const PLAYERS_SHOWN = 5

type PositionTableProps = { name: string; players: PlayerSummary[]; by: TopBy }

function PositionTable({ name, players, by }: PositionTableProps) {
  return (
    <Table>
      <TableCaption className="sr-only">
        {name} ranked by {RANKINGS[by].label.toLowerCase()}
      </TableCaption>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead className="pl-0">{name}</TableHead>
          <TableHead className="pr-0 text-right">{RANKINGS[by].column}</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {players.map((player) => (
          <TableRow key={player.id} className="h-12 hover:bg-transparent">
            <TableCell className="w-full max-w-0 py-1 pl-0 whitespace-normal">
              <PlayerIdentity player={player} />
            </TableCell>
            <TableCell className="pr-0 text-right font-mono text-[13px] font-semibold tabular-nums">
              {RANKINGS[by].value(player)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

type PositionTablesProps = { top: TopPlayersData; by: TopBy; stale: boolean }

function PositionTables({ top, by, stale }: PositionTablesProps) {
  return (
    <Tile
      aria-label="Top players in each position"
      className={cn(
        'grid grid-cols-2 gap-x-6 gap-y-6 p-4 transition-opacity duration-200 min-[900px]:grid-cols-4 min-[900px]:gap-x-8 sm:p-6',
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
  )
}

type TablesOrStateProps = { query: TopPlayersQuery; by: TopBy }

/** Exactly one of: the tables, the empty sentence, the loading skeleton or the error. */
function TablesOrState({ query, by }: TablesOrStateProps) {
  if (query.data && hasPlayers(query.data)) {
    return <PositionTables top={query.data} by={by} stale={query.isPlaceholderData} />
  }
  if (query.data) {
    return (
      <Tile>
        <p className="text-muted-foreground">No players are stored yet.</p>
      </Tile>
    )
  }
  if (query.isPending) {
    return (
      <Skeleton role="status" aria-label="Loading top players" className="h-[330px] rounded-3xl" />
    )
  }
  return (
    <ErrorState
      message={`Top players could not be loaded (${query.error.message}).`}
      onRetry={() => void query.refetch()}
    />
  )
}

type TopPlayersProps = { by: TopBy; onByChange: (by: TopBy) => void }

/** The five best players in each position, side by side, ranked by total points or form. */
export function TopPlayers({ by, onByChange }: TopPlayersProps) {
  const query = useTopPlayers(by)

  return (
    <section aria-labelledby="top-players-heading" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <h2 id="top-players-heading" className="text-xl font-semibold tracking-[-0.03em]">
          Top players
        </h2>
        <RankingChips by={by} onChange={onByChange} />
      </div>
      <TablesOrState query={query} by={by} />
    </section>
  )
}
