import { useEffect, useRef, useState } from 'react'

const TYPING_PAUSE_MS = 300

/**
 * Text for an input whose value is stored elsewhere, such as the URL.
 * Typing shows at once and reaches `onCommit` once it pauses.
 * A `value` that changes to anything other than the committed text replaces the text.
 */
export function useDebouncedText(value: string, onCommit: (text: string) => void) {
  const [text, setText] = useState(value)
  const committed = useRef(value)
  const latestOnCommit = useRef(onCommit)

  useEffect(() => {
    latestOnCommit.current = onCommit
  })

  useEffect(() => {
    if (value !== committed.current) {
      committed.current = value
      setText(value)
    }
  }, [value])

  useEffect(() => {
    if (text === committed.current) {
      return
    }
    const timer = setTimeout(() => {
      committed.current = text
      latestOnCommit.current(text)
    }, TYPING_PAUSE_MS)
    return () => clearTimeout(timer)
  }, [text])

  return [text, setText] as const
}
