import { type QueryClient, useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'

import { ApiError } from '@/api/client'
import { type TierListWrite, updateTierList } from '@/api/tier-lists'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'
import { type TierListStore, toTierListWrite } from '@/stores/tier-list-store'

const SAVE_DELAY_MS = 1000
const SAVE_KEY = ['tier-lists', 'save']

export type SaveState = 'saved' | 'saving' | 'failed'

/** What stopped a save: the server's answer, or no answer at all. */
export function saveFailureReason(error: Error | null): string {
  return error instanceof ApiError
    ? 'The server answered with an error.'
    : 'The server could not be reached.'
}

/** Resolves once no save of a Tier List is running or waiting its turn. */
export function savesFinished(queryClient: QueryClient): Promise<void> {
  return new Promise((resolve) => {
    function resolveWhenNoneLeft() {
      if (queryClient.isMutating({ mutationKey: SAVE_KEY }) === 0) {
        stopWatching()
        resolve()
      }
    }
    const stopWatching = queryClient.getMutationCache().subscribe(resolveWhenNoneLeft)
    resolveWhenNoneLeft()
  })
}

/**
 * Saves the whole Tier List a second after the last edit. Saves run one at a time in the order
 * they were asked for. When the page is left, an edit that is still waiting or whose save failed
 * is saved then, and a save that fails after that says so in a toast.
 */
export function useAutosave(tierListId: number, store: TierListStore) {
  const queryClient = useQueryClient()
  const timer = useRef<number>(undefined)
  const hasLeft = useRef(false)
  const lastSaveFailed = useRef(false)
  const [isWaiting, setIsWaiting] = useState(false)

  const { mutate, isPending, error } = useMutation({
    mutationKey: SAVE_KEY,
    mutationFn: (contents: TierListWrite) => updateTierList(tierListId, contents),
    scope: { id: `tier-list-${tierListId}` },
    onMutate: () => {
      lastSaveFailed.current = false
    },
    onError: (failure) => {
      lastSaveFailed.current = true
      reloadSessionIfSignedOut(queryClient, failure)
      if (hasLeft.current) {
        toast.error(
          `Your last edit to the Tier List was not saved. ${saveFailureReason(failure)} Make it again.`,
        )
      }
    },
  })

  function saveNow() {
    window.clearTimeout(timer.current)
    timer.current = undefined
    setIsWaiting(false)
    mutate(toTierListWrite(store.getState()))
  }

  function saveSoon() {
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(saveNow, SAVE_DELAY_MS)
    setIsWaiting(true)
  }

  useEffect(() => {
    hasLeft.current = false
    return () => {
      hasLeft.current = true
      if (timer.current !== undefined || lastSaveFailed.current) {
        window.clearTimeout(timer.current)
        mutate(toTierListWrite(store.getState()))
      }
    }
  }, [mutate, store])

  const saveState: SaveState = isWaiting || isPending ? 'saving' : error ? 'failed' : 'saved'

  return { saveState, saveError: error, saveSoon, retrySave: saveNow }
}
