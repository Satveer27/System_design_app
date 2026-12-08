import { Plus, X } from 'lucide-react'
import { useId } from 'react'

import type { PlayerSummary } from '@/api/players'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { PlayerSearch, RowActionButton, RowActionNote } from '@/features/players/player-search'
import type { PlayerSearchQuery } from '@/features/players/use-player-search'
import type { Tier } from '@/stores/tier-list-store'

type TierPickerProps = { tiers: Tier[]; chosen: Tier; onChoose: (tierKey: string) => void }

/** The tier a new player goes to, picked from the Tier List's tiers. */
function TierPicker({ tiers, chosen, onChoose }: TierPickerProps) {
  const id = useId()

  return (
    <div className="flex items-center gap-3">
      <Label htmlFor={id} className="text-xs text-muted-foreground">
        Add to tier
      </Label>
      <Select value={chosen.key} onValueChange={onChoose}>
        <SelectTrigger id={id} size="sm" className="max-w-56 min-w-24">
          <SelectValue>{chosen.label}</SelectValue>
        </SelectTrigger>
        <SelectContent position="popper" align="start">
          {tiers.map((tier) => (
            <SelectItem key={tier.key} value={tier.key}>
              {tier.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  )
}

type TierPlayerSearchProps = {
  search: PlayerSearchQuery
  tiers: Tier[]
  /** The tier a new player goes to. Undefined when the Tier List has no tiers. */
  addTo: Tier | undefined
  onChooseTier: (tierKey: string) => void
  onAdd: (player: PlayerSummary, tierKey: string) => void
  onRemove: (playerId: number) => void
}

/** The player search, with a control per player to add him to the chosen tier or remove him. */
export function TierPlayerSearch({
  search,
  tiers,
  addTo,
  onChooseTier,
  onAdd,
  onRemove,
}: TierPlayerSearchProps) {
  const rankedIds = new Set(tiers.flatMap((tier) => tier.players.map((player) => player.id)))

  function rowAction(player: PlayerSummary) {
    if (rankedIds.has(player.id)) {
      return (
        <RowActionButton
          icon={X}
          word="Remove"
          label={`Remove ${player.web_name} from the Tier List`}
          onClick={() => onRemove(player.id)}
        />
      )
    }
    if (!addTo) {
      return <RowActionNote>No tier</RowActionNote>
    }
    return (
      <RowActionButton
        icon={Plus}
        word="Add"
        label={`Add ${player.web_name} to tier ${addTo.label}`}
        onClick={() => onAdd(player, addTo.key)}
      />
    )
  }

  return (
    <PlayerSearch
      search={search}
      hint={
        addTo
          ? 'A new player goes to the end of the tier chosen here. A player is in a Tier List once.'
          : 'Add a tier first. Players go into tiers.'
      }
      rowAction={{ heading: 'Tier List', render: rowAction }}
    >
      {addTo && <TierPicker tiers={tiers} chosen={addTo} onChoose={onChooseTier} />}
    </PlayerSearch>
  )
}
