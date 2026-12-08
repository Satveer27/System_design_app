import { Plus, X } from 'lucide-react'
import { useRef } from 'react'

import type { PlayerSummary } from '@/api/players'
import { Button } from '@/components/ui/button'
import { PLAYER_COLUMNS } from '@/features/players/player-columns'
import { PlayerFilterBar } from '@/features/players/player-filter-bar'
import { PlayerList } from '@/features/players/player-list'
import { usePlayerFilters } from '@/features/players/use-player-filters'
import { usePlayerList } from '@/features/players/use-player-list'
import type { SquadMember } from '@/stores/plan-store'

import { freePlace, SQUAD_SIZE } from './placement'

const PAGE_SIZE = 10
const SHOWN_STATS = ['price', 'fpl_expected_points_next', 'total_points']
const COLUMNS = SHOWN_STATS.flatMap((sort) =>
  PLAYER_COLUMNS.filter((column) => column.sort === sort),
)
/** Under 640px the button shows its icon only, and takes touches 8px past each edge. */
const ACTION_BUTTON = 'relative max-sm:after:absolute max-sm:after:-inset-2'
const ACTION_WORD = 'max-sm:hidden'

type PlanActionProps = {
  player: PlayerSummary
  squad: SquadMember[]
  onAdd: (player: PlayerSummary) => void
  onRemove: (playerId: number) => void
}

/** Removes a player who is in the Plan, adds one who has a place to take, or says there is no room. */
function PlanAction({ player, squad, onAdd, onRemove }: PlanActionProps) {
  if (squad.some((member) => member.player.id === player.id)) {
    return (
      <Button
        variant="secondary"
        size="sm"
        aria-label={`Remove ${player.web_name} from the Plan`}
        className={ACTION_BUTTON}
        onClick={() => onRemove(player.id)}
      >
        <X aria-hidden />
        <span className={ACTION_WORD}>Remove</span>
      </Button>
    )
  }
  if (freePlace(squad, player.position) === null) {
    return (
      <span className="inline-block text-xs leading-tight text-muted-foreground max-sm:w-9 max-sm:whitespace-normal">
        No room
      </span>
    )
  }
  return (
    <Button
      variant="secondary"
      size="sm"
      aria-label={`Add ${player.web_name} to the Plan`}
      className={ACTION_BUTTON}
      onClick={() => onAdd(player)}
    >
      <Plus aria-hidden />
      <span className={ACTION_WORD}>Add</span>
    </Button>
  )
}

type PlayerSearchPanelProps = Omit<PlanActionProps, 'player'>

/** The player table's filters over a short table, with a control per player to add or remove him. */
export function PlayerSearchPanel({ squad, onAdd, onRemove }: PlayerSearchPanelProps) {
  const { filters, update } = usePlayerFilters()
  const query = usePlayerList(filters, PAGE_SIZE)
  const sectionRef = useRef<HTMLElement>(null)

  function goToPage(page: number) {
    update({ page })
    sectionRef.current?.scrollIntoView()
  }

  return (
    <section
      ref={sectionRef}
      aria-labelledby="add-players-heading"
      className="flex min-w-0 scroll-mt-20 flex-col gap-4"
    >
      <div className="flex flex-col gap-1">
        <h2 id="add-players-heading" className="text-xl font-semibold tracking-[-0.03em]">
          Add players
        </h2>
        <p className="min-h-8 text-xs text-muted-foreground">
          {squad.length >= SQUAD_SIZE
            ? 'The squad is full. Remove a player to add another.'
            : 'A new player starts when the eleven has room for his position. Otherwise he goes to the bench.'}
        </p>
      </div>
      <PlayerFilterBar filters={filters} update={update} />
      <PlayerList
        query={query}
        filters={filters}
        update={update}
        onPage={goToPage}
        pageSize={PAGE_SIZE}
        columns={COLUMNS}
        rowAction={{
          heading: 'Plan',
          render: (player) => (
            <PlanAction player={player} squad={squad} onAdd={onAdd} onRemove={onRemove} />
          ),
        }}
      />
    </section>
  )
}
