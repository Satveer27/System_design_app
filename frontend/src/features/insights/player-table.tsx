import type { ReactNode } from 'react'
import { Link } from 'react-router'

import type { PlayerSummary } from '@/api/insights'
import { PlayerPortrait } from '@/components/player-portrait'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatPrice } from '@/lib/format'
import { cn, FOCUS_RING } from '@/lib/utils'

export type PlayerRow = {
  /** The row's React key; the player's ID when not set. */
  key?: string
  player: PlayerSummary
  value: ReactNode
  detail: string
  note?: string
}

type PlayerTableProps = {
  label: string
  valueLabel: string
  rows: PlayerRow[]
  emptyMessage: string
}

export function PlayerTable({ label, valueLabel, rows, emptyMessage }: PlayerTableProps) {
  if (rows.length === 0) {
    return <p className="py-4 text-muted-foreground">{emptyMessage}</p>
  }

  return (
    <Table aria-label={label} className="table-fixed">
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead scope="col" className="pl-0">
            Player
          </TableHead>
          <TableHead scope="col" className="w-29 pr-0 text-right">
            {valueLabel}
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.key ?? row.player.id} className="hover:bg-transparent">
            <TableCell className="py-1.5 pl-0 whitespace-normal">
              <PlayerCell player={row.player} note={row.note} />
            </TableCell>
            <TableCell className="py-1.5 pr-0 text-right font-mono tabular-nums">
              <div className="text-[13px] font-semibold">{row.value}</div>
              <div className="text-[11px] text-muted-foreground">{row.detail}</div>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function PlayerCell({ player, note }: Pick<PlayerRow, 'player' | 'note'>) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <PlayerPortrait position={player.position} />
      <div className="min-w-0">
        <Link
          to={`/players/${player.id}`}
          className={cn(
            'inline-block max-w-full truncate rounded-sm align-top font-medium underline-offset-4 hover:underline',
            FOCUS_RING,
          )}
        >
          {player.web_name}
        </Link>
        <p className="truncate text-xs text-muted-foreground">
          {player.club.short_name} · {player.position} ·{' '}
          <span className="font-mono">{formatPrice(player.price)}</span>
        </p>
        {note && <p className="mt-0.5 text-xs text-muted-foreground">{note}</p>}
      </div>
    </div>
  )
}
