import { X } from 'lucide-react'
import { useRef, useState } from 'react'

import { LastUpdated } from '@/components/last-updated'
import { Button } from '@/components/ui/button'
import { PlayerIdentity } from '@/features/players/player-identity'
import { formatPrice } from '@/lib/format'
import { cn, FOCUS_RING } from '@/lib/utils'
import type { SquadMember } from '@/stores/plan-store'

import { PlanPitch } from './plan-pitch'
import { PlanFigures, PlanRules, SaveStatus } from './plan-verdict'
import { PlayerSearchPanel } from './player-search-panel'
import type { OpenPlan } from './use-open-plan'
import { usePlanEditor } from './use-plan-editor'

type SelectedPlayerProps = { member: SquadMember | undefined; onRemove: (playerId: number) => void }

/** The selected player with his price and a button that removes him, or how to select one. */
function SelectedPlayer({ member, onRemove }: SelectedPlayerProps) {
  if (!member) {
    return (
      <p className="flex min-h-14 items-center text-xs text-muted-foreground">
        Select a player on the pitch or the bench to remove him.
      </p>
    )
  }
  const { player } = member

  return (
    <div className="flex min-h-14 items-center gap-3 rounded-2xl border bg-card px-3 py-2">
      <div className="min-w-0 flex-1">
        <PlayerIdentity player={player} withPosition />
      </div>
      <span className="font-mono text-[13px] tabular-nums">{formatPrice(player.price)}</span>
      <Button variant="secondary" size="sm" onClick={() => onRemove(player.id)}>
        <X aria-hidden />
        Remove
      </Button>
    </div>
  )
}

/** The Plan's pitch with its figures and rules, beside the panel that adds and removes players. */
export function PlanBuilder({ openPlan }: { openPlan: OpenPlan }) {
  const editor = usePlanEditor(openPlan)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const selected = editor.squad.find((member) => member.player.id === selectedId)
  const selectionRef = useRef<HTMLDivElement>(null)

  /** Removes the player, and the selection when it is his. */
  function remove(playerId: number) {
    editor.remove(playerId)
    if (playerId === selectedId) {
      setSelectedId(null)
    }
  }

  /** Removes the selected player and moves keyboard focus to the box that held him. */
  function removeSelected(playerId: number) {
    remove(playerId)
    selectionRef.current?.focus()
  }

  return (
    <>
      <div className="flex min-h-8 flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <LastUpdated at={editor.saved.data_updated_at} />
        <SaveStatus state={editor.saveState} error={editor.saveError} onRetry={editor.retrySave} />
      </div>
      <PlanFigures plan={editor.saved} squadSize={editor.squad.length} />
      <div className="grid items-start gap-x-6 gap-y-8 min-[900px]:grid-cols-2">
        <div className="flex min-w-0 flex-col gap-4">
          <p className="text-xs text-muted-foreground">
            FPL expected is FPL&rsquo;s expected points for the starters, with the captain counted
            twice.
          </p>
          <PlanPitch
            squad={editor.squad}
            selectedId={selectedId}
            arrivingId={editor.lastAddedId}
            onSelect={(playerId) => setSelectedId(playerId === selectedId ? null : playerId)}
          />
          <div ref={selectionRef} tabIndex={-1} className={cn('rounded-2xl', FOCUS_RING)}>
            <SelectedPlayer member={selected} onRemove={removeSelected} />
          </div>
          <PlanRules plan={editor.saved} />
        </div>
        <PlayerSearchPanel squad={editor.squad} onAdd={editor.add} onRemove={remove} />
      </div>
    </>
  )
}
