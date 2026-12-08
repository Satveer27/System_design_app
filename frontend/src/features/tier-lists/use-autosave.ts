import { type QueryClient, useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import { type TierListWrite, updateTierList } from '@/api/tier-lists'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'
import { type TierListStore, toTierListWrite } from '@/stores/tier-list-store'

const SAVE_DELAY_MS = 1000
const SAVE_KEY = ['tier-lists', 'save']

export type SaveState = 'saved' | 'saving' | 'failed'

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
 * they were asked for. An edit still waiting when the page is left is saved then.
 */
export function useAutosave(tierListId: number, store: TierListStore) {
  const queryClient = useQueryClient()
  const timer = useRef<number>(undefined)
  const [isWaiting, setIsWaiting] = useState(false)

  const { mutate, isPending, error } = useMutation({
    mutationKey: SAVE_KEY,
    mutationFn: (contents: TierListWrite) => updateTierList(tierListId, contents),
    scope: { id: `tier-list-${tierListId}` },
    onError: (failure) => reloadSessionIfSignedOut(queryClient, failure),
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
    return () => {
      if (timer.current !== undefined) {
        window.clearTimeout(timer.current)
        mutate(toTierListWrite(store.getState()))
      }
    }
  }, [mutate, store])

  const saveState: SaveState = isWaiting || isPending ? 'saving' : error ? 'failed' : 'saved'

  return { saveState, saveError: error, saveSoon, retrySave: saveNow }
}
