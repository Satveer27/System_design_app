import type { ReactNode } from 'react'
import { Link } from 'react-router'

import type { components } from '@/api/schema'
import { PlayerPortrait } from '@/components/player-portrait'
import { formatPrice } from '@/lib/format'

export type PlayerRow = {
  /** Defaults to the player's ID; set it when a player can appear twice in one list. */
  key?: string
  player: components['schemas']['PlayerSummary']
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

const HEADER_CELL = 'pb-2 font-mono text-[10px] font-normal tracking-[0.08em] text-faint uppercase'

export function PlayerTable({ label, valueLabel, rows, emptyMessage }: PlayerTableProps) {
  if (rows.length === 0) {
    return <p className="py-4 text-muted-foreground">{emptyMessage}</p>
  }

  return (
    <table aria-label={label} className="w-full table-fixed">
      <thead>
        <tr className="border-b border-divider">
          <th scope="col" className={`${HEADER_CELL} text-left`}>
            Player
          </th>
          <th scope="col" className={`${HEADER_CELL} w-28 text-right`}>
            {valueLabel}
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.key ?? row.player.id} className="border-b border-divider last:border-0">
            <td className="py-1.5 pr-3">
              <PlayerCell player={row.player} note={row.note} />
            </td>
            <td className="py-1.5 text-right font-mono tabular-nums">
              <div className="text-[13px] font-semibold">{row.value}</div>
              <div className="text-[11px] text-muted-foreground">{row.detail}</div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function PlayerCell({ player, note }: Pick<PlayerRow, 'player' | 'note'>) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <PlayerPortrait position={player.position} />
      <div className="min-w-0">
        <Link
          to={`/players/${player.id}`}
          className="inline-block max-w-full truncate align-top font-medium underline-offset-4 hover:underline focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-3 focus-visible:outline-ring"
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
