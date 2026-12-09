import { CircleAlert } from 'lucide-react'
import { type ComponentProps, type FormEvent, useId, useState } from 'react'

import type { AccountChanges } from '@/api/account'
import { ApiError, failureMessage } from '@/api/client'
import { StatusIndicator } from '@/components/status-indicator'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

import { useUpdateAccount } from './use-account'

type FieldFormProps = {
  label: string
  help: string
  /** The value the account holds now. */
  savedValue: string
  inputProps?: ComponentProps<typeof Input>
  /** Why the typed value cannot be sent, or null when it can. */
  findProblem: (value: string) => string | null
  toChanges: (value: string) => AccountChanges
  /** What to say for each error status the API answers with. */
  errorMessages: Record<number, string>
  /** What to say after a save, given the value the account now holds. "Saved" when left out. */
  describeSave?: (savedValue: string) => string
}

function saveErrorMessage(error: Error, messages: Record<number, string>): string {
  const known = error instanceof ApiError ? messages[error.status] : undefined
  return known ?? `This could not be saved. ${failureMessage(error)}`
}

/** One account field with its own Save button. Its errors appear under the input. */
export function FieldForm({
  label,
  help,
  savedValue,
  inputProps,
  findProblem,
  toChanges,
  errorMessages,
  describeSave,
}: FieldFormProps) {
  const id = useId()
  const [value, setValue] = useState(savedValue)
  const [problem, setProblem] = useState<string | null>(null)
  const { mutate, reset, error, isPending, isSuccess } = useUpdateAccount()

  const typed = value.trim()
  const isUnchanged = typed === savedValue
  const cannotSave = isUnchanged || isPending
  const fieldError = problem ?? (error && saveErrorMessage(error, errorMessages))

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setValue(typed)
    if (cannotSave) return
    const found = findProblem(typed)
    setProblem(found)
    if (found === null) mutate(toChanges(typed))
  }

  function handleChange(nextValue: string) {
    setValue(nextValue)
    setProblem(null)
    reset()
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-2">
      <label htmlFor={`${id}-input`} className="font-medium">
        {label}
      </label>
      <div className="flex gap-2">
        <Input
          {...inputProps}
          id={`${id}-input`}
          value={value}
          onChange={(event) => handleChange(event.target.value)}
          aria-invalid={fieldError ? true : undefined}
          aria-describedby={`${id}-help ${id}-error`}
          className="flex-1"
        />
        <Button
          type="submit"
          variant="secondary"
          size="touch"
          className="aria-disabled:pointer-events-none aria-disabled:opacity-50"
          aria-disabled={cannotSave}
        >
          {isPending ? 'Saving' : 'Save'}
        </Button>
      </div>
      <p id={`${id}-error`} role="alert" className="empty:hidden">
        {fieldError && (
          <span className="flex items-start gap-2">
            <CircleAlert aria-hidden className="h-5 w-4 shrink-0 text-bad" />
            {fieldError}
          </span>
        )}
      </p>
      <p role="status" className="empty:hidden">
        {isSuccess && isUnchanged && (
          <StatusIndicator status="ok" label={describeSave?.(savedValue) ?? 'Saved'} />
        )}
      </p>
      <p id={`${id}-help`} className="text-xs text-muted-foreground">
        {help}
      </p>
    </form>
  )
}
