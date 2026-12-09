import type { ReactNode } from 'react'
import { Link } from 'react-router'

import type { PlayerSummary } from '@/api/insights'
import { ClubCrest } from '@/components/club-crest'
import { PlayerPortrait } from '@/components/player-portrait'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatPrice } from '@/lib/format'
import { cn, FOCUS_RING } from '@/lib/utils'

export type PlayerRow = {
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
    <div className="-mx-2">
      <Table className="table-fixed">
        <TableCaption className="sr-only">{label}</TableCaption>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead scope="col">Player</TableHead>
            <TableHead scope="col" className="w-31 text-right">
              {valueLabel}
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.player.id}>
              <TableCell className="whitespace-normal">
                <PlayerCell player={row.player} note={row.note} />
              </TableCell>
              <TableCell className="text-right font-mono tabular-nums">
                <div className="text-[13px] font-semibold">{row.value}</div>
                <div className="text-[11px] text-muted-foreground">{row.detail}</div>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

function PlayerCell({ player, note }: Pick<PlayerRow, 'player' | 'note'>) {
  return (
    <div className="relative flex min-w-0 items-center gap-3">
      <PlayerPortrait code={player.code} position={player.position} />
      <div className="min-w-0 leading-4.5">
        <Link
          to={`/players/${player.id}`}
          className={cn(
            'inline-block max-w-full truncate rounded-sm align-top font-medium underline-offset-4 after:absolute after:-inset-2 hover:underline',
            FOCUS_RING,
          )}
        >
          {player.web_name}
        </Link>
        <p className="text-xs text-muted-foreground">
          <ClubCrest club={player.club} className="gap-1" crestClassName="size-3" /> · {player.position}{' '}
          <span className="whitespace-nowrap">
            · <span className="font-mono">{formatPrice(player.price)}</span>
          </span>
        </p>
        {note && <p className="relative text-xs text-muted-foreground">{note}</p>}
      </div>
    </div>
  )
}
