import { useRef } from 'react'

import { LastUpdated } from '@/components/last-updated'
import { SaveStatus } from '@/components/save-status'
import { cn, FOCUS_RING } from '@/lib/utils'

import { FormationPicker } from './formation-picker'
import { PlanPitch } from './plan-pitch'
import { PlanFigures, PlanRules } from './plan-verdict'
import { PlayerSearchPanel } from './player-search-panel'
import { SelectedPlayer } from './selected-player'
import type { OpenPlan } from './use-open-plan'
import { usePitchMoves } from './use-pitch-moves'
import { usePlanEditor } from './use-plan-editor'

/** The Plan's pitch with its figures and rules, beside the panel that adds and removes players. */
export function PlanBuilder({ openPlan }: { openPlan: OpenPlan }) {
  const editor = usePlanEditor(openPlan)
  const moves = usePitchMoves(editor)
  const selected = editor.squad.find((member) => member.player.id === moves.selectedId)
  const selectionRef = useRef<HTMLDivElement>(null)

  /** Removes the selected player and moves keyboard focus to the box that held him. */
  function removeSelected(playerId: number) {
    moves.remove(playerId)
    selectionRef.current?.focus()
  }

  return (
    <>
      <div className="flex min-h-8 flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <LastUpdated at={editor.saved.data_updated_at} />
        <SaveStatus
          state={editor.saveState}
          error={editor.saveError}
          failedNote="The figures and rules are for the last saved Plan."
          onRetry={editor.retrySave}
        />
      </div>
      <PlanFigures plan={editor.saved} squadSize={editor.squad.length} />
      <div className="grid items-start gap-x-6 gap-y-8 min-[900px]:grid-cols-2">
        <div className="flex min-w-0 flex-col gap-4">
          <p className="text-xs text-muted-foreground">
            FPL expected is FPL&rsquo;s expected points for the starters, with the captain counted
            twice.
          </p>
          <FormationPicker squad={editor.squad} onChange={editor.changeFormation} />
          <PlanPitch
            squad={editor.squad}
            captainId={editor.captainId}
            viceCaptainId={editor.viceCaptainId}
            arrivedIds={editor.arrivedIds}
            moves={moves}
          />
          <div ref={selectionRef} tabIndex={-1} className={cn('rounded-2xl', FOCUS_RING)}>
            <SelectedPlayer
              member={selected}
              captainId={editor.captainId}
              viceCaptainId={editor.viceCaptainId}
              onCaptain={editor.setCaptain}
              onViceCaptain={editor.setViceCaptain}
              onRemove={removeSelected}
            />
          </div>
          <PlanRules plan={editor.saved} />
        </div>
        <PlayerSearchPanel squad={editor.squad} onAdd={editor.add} onRemove={moves.remove} />
      </div>
    </>
  )
}
