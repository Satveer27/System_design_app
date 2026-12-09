import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useStore } from 'zustand'

import type { SaveState } from '@/components/save-status'
import { failureReason, isUnauthorised } from '@/api/client'
import { type PlanUpdate, updatePlan } from '@/api/plans'
import type { PlayerSummary } from '@/api/players'
import { createPlanStore, type Place, toPlanUpdate } from '@/stores/plan-store'

import { type Formation, formationSwaps } from './formation'
import { freePlace } from './placement'
import { useAutosave } from './use-autosave'
import type { OpenPlan } from './use-open-plan'
import { planScope, usePlanChangeHandlers } from './use-plans'

/**
 * The Plan being edited. Each edit changes the Plan at once. The whole Plan is saved shortly
 * after the last edit, and at once when the page is left; saves run one at a time. `saved` is the
 * last answer, with the API's verdict.
 */
export function usePlanEditor({ plan, players }: OpenPlan) {
  const planChange = usePlanChangeHandlers()
  const [store] = useState(() => createPlanStore(plan, players))
  const squad = useStore(store, (state) => state.squad)
  const captainId = useStore(store, (state) => state.captainId)
  const viceCaptainId = useStore(store, (state) => state.viceCaptainId)
  const [saved, setSaved] = useState(plan)
  const [arrivedIds, setArrivedIds] = useState<number[]>([])
  const hasLeft = useRef(false)
  const lastSaveFailed = useRef(false)

  useEffect(() => {
    hasLeft.current = false
    return () => {
      hasLeft.current = true
    }
  }, [])

  const save = useMutation({
    mutationFn: (contents: PlanUpdate) => updatePlan(plan.id, contents),
    scope: planScope(plan.id),
    onSuccess: (answer) => {
      lastSaveFailed.current = false
      setSaved(answer)
      void planChange.onSuccess()
    },
    onError: (error) => {
      lastSaveFailed.current = !isUnauthorised(error)
      planChange.onError(error)
      if (hasLeft.current) {
        toast.error(
          `Your last edit to the Plan was not saved. ${failureReason(error)} Make it again.`,
        )
      }
    },
  })
  const { isWaiting, saveSoon, saveNow } = useAutosave(
    () => save.mutate(toPlanUpdate(store.getState())),
    () => lastSaveFailed.current,
  )

  /** An edit that is waiting or being saved shows as saving, also after an earlier save failed. */
  function saveState(): SaveState {
    if (isWaiting || save.isPending) return 'saving'
    return save.isError ? 'failed' : 'saved'
  }

  /** Adds the player in the place a new player of his position takes. Does nothing without one. */
  function add(player: PlayerSummary) {
    const place = freePlace(store.getState().squad, player.position)
    if (place === null) {
      return
    }
    store.getState().addPlayer(player, place)
    setArrivedIds([player.id])
    saveSoon()
  }

  function remove(playerId: number) {
    store.getState().removePlayer(playerId)
    saveSoon()
  }

  function move(playerId: number, place: Place) {
    store.getState().movePlayer(playerId, place)
    setArrivedIds([playerId])
    saveSoon()
  }

  function swap(firstId: number, secondId: number) {
    store.getState().swapPlayers(firstId, secondId)
    setArrivedIds([firstId, secondId])
    saveSoon()
  }

  /** Swaps starters and bench players until the eleven has the formation. Does nothing when it cannot. */
  function changeFormation(formation: Formation) {
    const swaps = formationSwaps(store.getState().squad, formation)
    if (swaps === null) {
      return
    }
    store.getState().changeFormation(swaps)
    setArrivedIds(swaps.flat())
    saveSoon()
  }

  function setCaptain(playerId: number) {
    store.getState().setCaptain(playerId)
    saveSoon()
  }

  function setViceCaptain(playerId: number) {
    store.getState().setViceCaptain(playerId)
    saveSoon()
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
    saveState: saveState(),
    saveError: save.error,
    retrySave: saveNow,
  }
}

export type PlanEditor = ReturnType<typeof usePlanEditor>
