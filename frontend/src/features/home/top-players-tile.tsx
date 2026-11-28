import { Tile } from '@/components/bento'
import { StatusIndicator } from '@/components/status-indicator'

import { formatPrice } from './format'
import type { Player } from './sample-data'

export function TopPlayersTile({ players }: { players: Player[] }) {
  return (
    <Tile title="Top players by FPL's expected points" className="lg:col-span-7">
      <ol className="divide-y">
        {players.map((player) => (
          <li key={player.name} className="flex items-center gap-4 py-3 first:pt-0 last:pb-0">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-x-2">
                <span className="text-base font-medium">{player.name}</span>
                <StatusIndicator {...player.availability} />
              </div>
              <div className="text-xs text-muted-foreground">
                {player.position}, {player.club}, {formatPrice(player.price)}
              </div>
            </div>
            <div className="text-right">
              <div className="font-mono text-xl font-semibold tabular-nums">
                {player.expectedPoints.toFixed(1)}
              </div>
              <div className="text-xs text-muted-foreground">FPL xPts</div>
            </div>
          </li>
        ))}
      </ol>
    </Tile>
  )
}
