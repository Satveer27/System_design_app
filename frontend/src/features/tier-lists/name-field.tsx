import { type ComponentProps, useRef, useState } from 'react'

import { Input } from '@/components/ui/input'

type NameFieldProps = Omit<ComponentProps<typeof Input>, 'value' | 'onChange' | 'onBlur'> & {
  /** The name as it is kept. */
  name: string
  onRename: (name: string) => void
}

/**
 * A name edited in place. It is kept on Enter or on leaving the field, without the spaces around
 * it. A field left empty, or left with Escape, goes back to the kept name. Other props go to the
 * input.
 */
export function NameField({ name, onRename, ...inputProps }: NameFieldProps) {
  const [draft, setDraft] = useState(name)
  const isCancelled = useRef(false)

  function keep() {
    if (isCancelled.current) {
      isCancelled.current = false
      setDraft(name)
      return
    }
    const typed = draft.trim()
    setDraft(typed || name)
    if (typed && typed !== name) {
      onRename(typed)
    }
  }

  return (
    <Input
      autoComplete="off"
      {...inputProps}
      value={draft}
      onChange={(event) => setDraft(event.target.value)}
      onBlur={keep}
      onKeyDown={(event) => {
        if (event.key === 'Enter') {
          event.currentTarget.blur()
        } else if (event.key === 'Escape') {
          event.stopPropagation()
          isCancelled.current = true
          event.currentTarget.blur()
        }
      }}
    />
  )
}
