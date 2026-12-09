import { useEffect, useRef, useState } from 'react'

export const AUTOSAVE_DELAY_MS = 800

/**
 * Calls `save` once, `AUTOSAVE_DELAY_MS` after the last `saveSoon()`. A save that is still
 * waiting when the component unmounts is made at once, and so is one that `retryOnLeave` asks
 * for. `isWaiting` is true from `saveSoon()` until `save` is called.
 */
export function useAutosave(save: () => void, retryOnLeave: () => boolean) {
  const latestSave = useRef(save)
  const latestRetryOnLeave = useRef(retryOnLeave)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const [isWaiting, setIsWaiting] = useState(false)

  useEffect(() => {
    latestSave.current = save
    latestRetryOnLeave.current = retryOnLeave
  })

  function cancelTimer() {
    if (timer.current !== null) {
      clearTimeout(timer.current)
      timer.current = null
    }
  }

  function saveNow() {
    cancelTimer()
    setIsWaiting(false)
    latestSave.current()
  }

  function saveSoon() {
    cancelTimer()
    timer.current = setTimeout(saveNow, AUTOSAVE_DELAY_MS)
    setIsWaiting(true)
  }

  useEffect(
    () => () => {
      if (timer.current !== null) {
        clearTimeout(timer.current)
        timer.current = null
        latestSave.current()
      } else if (latestRetryOnLeave.current()) {
        latestSave.current()
      }
    },
    [],
  )

  return { isWaiting, saveSoon, saveNow }
}
