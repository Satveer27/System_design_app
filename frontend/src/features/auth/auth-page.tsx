import { type ReactNode, type SubmitEvent, useEffect, useRef } from 'react'
import { flushSync } from 'react-dom'

import { PageContainer } from '@/components/app-shell'
import { Tile } from '@/components/bento'
import { Button } from '@/components/ui/button'

type AuthPageProps = {
  /** The browser tab's title. */
  title: string
  statement: string
  followUp: string
  /** The panel's content: a form or its outcome. */
  children: ReactNode
  /** Links to the other account pages, shown under the panel. */
  footer?: ReactNode
}

/** The shared layout of the account pages: a headline over one narrow panel. */
export function AuthPage({ title, statement, followUp, children, footer }: AuthPageProps) {
  return (
    <PageContainer className="py-12">
      <title>{`${title} · FPL Analytics`}</title>
      <div className="mx-auto flex max-w-[420px] flex-col gap-6">
        <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
          {statement} <span className="text-subtle">{followUp}</span>
        </h1>
        <Tile className="flex flex-col gap-4">{children}</Tile>
        {footer && (
          <div className="flex flex-col gap-2 text-[13px] text-muted-foreground">{footer}</div>
        )}
      </div>
    </PageContainer>
  )
}

type AuthFormProps = {
  submitLabel: string
  /** The button's label while `pending`. */
  pendingLabel: string
  pending: boolean
  /** Receives the submitted fields. */
  onSubmit: (form: FormData) => void
  /** The fields and any message, above the submit button. */
  children: ReactNode
}

function focusFirstInvalidField(form: HTMLFormElement | null) {
  form?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()
}

/**
 * A form validated by the page, with one submit button that is disabled while `pending`. After a
 * submit, and again when `pending` ends, focus moves to the first field the page marked invalid.
 */
export function AuthForm({
  submitLabel,
  pendingLabel,
  pending,
  onSubmit,
  children,
}: AuthFormProps) {
  const formRef = useRef<HTMLFormElement>(null)

  useEffect(() => {
    if (!pending) focusFirstInvalidField(formRef.current)
  }, [pending])

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    flushSync(() => onSubmit(new FormData(form)))
    focusFirstInvalidField(form)
  }

  return (
    <form ref={formRef} noValidate onSubmit={handleSubmit} className="flex flex-col gap-4">
      {children}
      <Button type="submit" disabled={pending}>
        {pending ? pendingLabel : submitLabel}
      </Button>
    </form>
  )
}
