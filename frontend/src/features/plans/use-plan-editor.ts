import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useStore } from 'zustand'

import { type PlanUpdate, updatePlan } from '@/api/plans'
import type { PlayerSummary } from '@/api/players'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'
import { createPlanStore, toPlanUpdate } from '@/stores/plan-store'

import { freePlace } from './placement'
import type { OpenPlan } from './use-open-plan'

/** What each state of the save request shows as. */
const SAVE_STATES = { idle: 'saved', success: 'saved', pending: 'saving', error: 'failed' } as const

export type SaveState = (typeof SAVE_STATES)[keyof typeof SAVE_STATES]

/**
 * The Plan being edited. Each edit changes the squad at once and saves the whole Plan; saves run
 * one at a time in the order of the edits. `saved` is the last answer, with the API's verdict.
 */
export function usePlanEditor({ plan, players }: OpenPlan) {
  const queryClient = useQueryClient()
  const [store] = useState(() => createPlanStore(plan, players))
  const squad = useStore(store, (state) => state.squad)
  const [saved, setSaved] = useState(plan)
  const [lastAddedId, setLastAddedId] = useState<number | null>(null)

  const save = useMutation({
    mutationFn: (contents: PlanUpdate) => updatePlan(plan.id, contents),
    scope: { id: `plan-${plan.id}` },
    onSuccess: (answer) => setSaved(answer),
    onError: (error) => reloadSessionIfSignedOut(queryClient, error),
  })

  function saveContents() {
    save.mutate(toPlanUpdate(store.getState()))
  }

  /** Adds the player in the place a new player of his position takes. Does nothing without one. */
  function add(player: PlayerSummary) {
    const place = freePlace(store.getState().squad, player.position)
    if (place === null) {
      return
    }
    store.getState().addPlayer(player, place)
    setLastAddedId(player.id)
    saveContents()
  }

  function remove(playerId: number) {
    store.getState().removePlayer(playerId)
    saveContents()
  }

  return {
    squad,
    saved,
    lastAddedId,
    add,
    remove,
    saveState: SAVE_STATES[save.status],
    saveError: save.error,
    retrySave: saveContents,
  }
}
