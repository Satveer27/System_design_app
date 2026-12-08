import { CircleAlert, CircleCheck, Eye, EyeOff } from 'lucide-react'
import { type ComponentProps, type ReactNode, useId, useState } from 'react'
import { Link } from 'react-router'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { cn, FOCUS_RING } from '@/lib/utils'

type FieldProps = ComponentProps<typeof Input> & {
  label: string
  /** Shown under the input in place of the hint, and marks the input invalid. */
  error?: string
  hint?: string
  /** A control shown inside the input's right edge. */
  action?: ReactNode
}

/** A labelled text input with its error or hint underneath. */
export function Field({ label, error, hint, action, ...props }: FieldProps) {
  const id = useId()
  const noteId = `${id}-note`

  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={id} className="text-xs text-muted-foreground">
        {label}
      </Label>
      <div className="relative">
        <Input
          id={id}
          aria-invalid={Boolean(error)}
          aria-describedby={error || hint ? noteId : undefined}
          className={cn('h-12 rounded-xl bg-surface-2 px-4 dark:bg-surface-2', action && 'pr-12')}
          {...props}
        />
        {action && <div className="absolute inset-y-0 right-2 flex items-center">{action}</div>}
      </div>
      {error ? (
        <p id={noteId} className="flex items-start gap-1.5 text-[13px] text-bad">
          <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
          {error}
        </p>
      ) : (
        hint && (
          <p id={noteId} className="text-xs text-muted-foreground">
            {hint}
          </p>
        )
      )}
    </div>
  )
}

/** A password input with a button that shows or hides what was typed. */
export function PasswordField({ label, ...props }: Omit<FieldProps, 'type' | 'action'>) {
  const [shown, setShown] = useState(false)
  const Icon = shown ? EyeOff : Eye

  return (
    <Field
      label={label}
      type={shown ? 'text' : 'password'}
      autoCapitalize="none"
      autoCorrect="off"
      spellCheck={false}
      action={
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label={`Show ${label.toLowerCase()}`}
          aria-pressed={shown}
          onClick={() => setShown(!shown)}
          className="text-muted-foreground"
        >
          <Icon aria-hidden className="size-[18px]" />
        </Button>
      }
      {...props}
    />
  )
}

/** Reads a text field of a submitted form. */
export function textField(form: FormData, name: string): string {
  const value = form.get(name)
  return typeof value === 'string' ? value : ''
}

/** The outcome of a form: `ok` for a success, `bad` for a failure. */
export function FormMessage({ tone, children }: { tone: 'ok' | 'bad'; children: ReactNode }) {
  const Icon = tone === 'ok' ? CircleCheck : CircleAlert

  return (
    <div
      role={tone === 'ok' ? 'status' : 'alert'}
      className={cn('flex items-start gap-2 rounded-2xl bg-surface-2 p-4', tone === 'bad' && 'text-bad')}
    >
      <Icon aria-hidden className={cn('mt-0.5 size-4 shrink-0', tone === 'ok' && 'text-ok')} />
      <p className="min-w-0 wrap-anywhere">{children}</p>
    </div>
  )
}

export function TextLink({ className, ...props }: ComponentProps<typeof Link>) {
  return (
    <Link
      className={cn('rounded-sm text-link underline-offset-4 hover:underline', FOCUS_RING, className)}
      {...props}
    />
  )
}
