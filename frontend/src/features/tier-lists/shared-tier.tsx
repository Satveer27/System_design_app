import { Link } from 'react-router'

import type { SharedTierList } from '@/api/tier-lists'
import { TOKEN_LIFT, TOKEN_SHAPE, TokenFace, tokenLabel } from '@/components/pitch-token'
import { cn, FOCUS_RING } from '@/lib/utils'

import { PLACE } from './tier-player'

type Tier = SharedTierList['tiers'][number]

/**
 * One tier of a shared Tier List, read-only: its name beside its players in order, or above them
 * under 640px. A player's token links to his player page.
 */
export function SharedTier({ tier }: { tier: Tier }) {
  return (
    <li className="flex gap-x-4 gap-y-3 rounded-[20px] border bg-card p-3 max-sm:flex-col sm:p-4">
      <h2 className="text-xl font-semibold tracking-[-0.03em] wrap-anywhere sm:w-40 sm:shrink-0">
        {tier.label}
      </h2>
      {tier.players.length === 0 ? (
        <p className="text-xs leading-7 text-muted-foreground">No players.</p>
      ) : (
        <ul
          aria-label={`Players in tier ${tier.label}`}
          className="flex min-w-0 flex-1 flex-wrap gap-y-3"
        >
          {tier.players.map((player) => (
            <li key={player.id} className={PLACE}>
              <Link
                to={`/players/${player.id}`}
                aria-label={tokenLabel(player)}
                className={cn(TOKEN_LIFT, TOKEN_SHAPE, FOCUS_RING)}
              >
                <TokenFace player={player} wrapName />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}
