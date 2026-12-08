import { Plus, X } from 'lucide-react'

import type { PlayerSummary } from '@/api/players'
import { PlayerSearch, RowActionButton, RowActionNote } from '@/features/players/player-search'
import { usePlayerSearch } from '@/features/players/use-player-search'
import type { SquadMember } from '@/stores/plan-store'

import { freePlace, SQUAD_SIZE } from './placement'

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
      <RowActionButton
        icon={X}
        word="Remove"
        label={`Remove ${player.web_name} from the Plan`}
        onClick={() => onRemove(player.id)}
      />
    )
  }
  if (freePlace(squad, player.position) === null) {
    return <RowActionNote>No room</RowActionNote>
  }
  return (
    <RowActionButton
      icon={Plus}
      word="Add"
      label={`Add ${player.web_name} to the Plan`}
      onClick={() => onAdd(player)}
    />
  )
}

type PlayerSearchPanelProps = Omit<PlanActionProps, 'player'>

/** The player search, with a control per player to add him to the Plan or remove him. */
export function PlayerSearchPanel({ squad, onAdd, onRemove }: PlayerSearchPanelProps) {
  const search = usePlayerSearch()

  return (
    <PlayerSearch
      search={search}
      hint={
        squad.length >= SQUAD_SIZE
          ? 'The squad is full. Remove a player to add another.'
          : 'A new player starts when the eleven has room for his position. Otherwise he goes to the bench.'
      }
      rowAction={{
        heading: 'Plan',
        render: (player) => (
          <PlanAction player={player} squad={squad} onAdd={onAdd} onRemove={onRemove} />
        ),
      }}
    />
  )
}
