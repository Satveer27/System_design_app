import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useStore } from 'zustand'

import { type PlanUpdate, updatePlan } from '@/api/plans'
import type { PlayerSummary } from '@/api/players'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'
import { createPlanStore, type Place, toPlanUpdate } from '@/stores/plan-store'

import { type Formation, formationSwaps } from './formation'
import { freePlace } from './placement'
import type { OpenPlan } from './use-open-plan'

/** What each state of the save request shows as. */
const SAVE_STATES = { idle: 'saved', success: 'saved', pending: 'saving', error: 'failed' } as const

export type SaveState = (typeof SAVE_STATES)[keyof typeof SAVE_STATES]

/**
 * The Plan being edited. Each edit changes the Plan at once and saves the whole of it; saves run
 * one at a time in the order of the edits. `saved` is the last answer, with the API's verdict.
 */
export function usePlanEditor({ plan, players }: OpenPlan) {
  const queryClient = useQueryClient()
  const [store] = useState(() => createPlanStore(plan, players))
  const squad = useStore(store, (state) => state.squad)
  const captainId = useStore(store, (state) => state.captainId)
  const viceCaptainId = useStore(store, (state) => state.viceCaptainId)
  const [saved, setSaved] = useState(plan)
  const [arrivedIds, setArrivedIds] = useState<number[]>([])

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
    setArrivedIds([player.id])
    saveContents()
  }

  function remove(playerId: number) {
    store.getState().removePlayer(playerId)
    saveContents()
  }

  function move(playerId: number, place: Place) {
    store.getState().movePlayer(playerId, place)
    setArrivedIds([playerId])
    saveContents()
  }

  function swap(firstId: number, secondId: number) {
    store.getState().swapPlayers(firstId, secondId)
    setArrivedIds([firstId, secondId])
    saveContents()
  }

  /** Swaps starters and bench players until the eleven has the formation. Does nothing when it cannot. */
  function changeFormation(formation: Formation) {
    const swaps = formationSwaps(store.getState().squad, formation)
    if (swaps === null) {
      return
    }
    store.getState().changeFormation(swaps)
    setArrivedIds(swaps.flat())
    saveContents()
  }

  function setCaptain(playerId: number) {
    store.getState().setCaptain(playerId)
    saveContents()
  }

  function setViceCaptain(playerId: number) {
    store.getState().setViceCaptain(playerId)
    saveContents()
  }

  return {
    squad,
    captainId,
    viceCaptainId,
    saved,
    arrivedIds,
    add,
    remove,
    move,
    swap,
    changeFormation,
    setCaptain,
    setViceCaptain,
    saveState: SAVE_STATES[save.status],
    saveError: save.error,
    retrySave: saveContents,
  }
}

export type PlanEditor = ReturnType<typeof usePlanEditor>
