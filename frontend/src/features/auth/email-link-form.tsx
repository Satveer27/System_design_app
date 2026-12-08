import { useState } from 'react'

import { Field, FormMessage, textField } from '@/components/form'

import { AuthForm } from './auth-page'
import { failureMessage } from '@/api/client'
import { emailError } from './validation'

type EmailLinkFormProps = {
  submitLabel: string
  pendingLabel: string
  defaultEmail?: string
  pending: boolean
  /** The failure of the last request, shown under the field. */
  error: Error | null
  /** Receives a valid email address. */
  onSubmit: (email: string) => void
  /** Called when the submitted address is not valid. */
  onInvalid: () => void
}

/** A form with one email field, for requests that send a link to that address. */
export function EmailLinkForm({
  submitLabel,
  pendingLabel,
  defaultEmail,
  pending,
  error,
  onSubmit,
  onInvalid,
}: EmailLinkFormProps) {
  const [fieldError, setFieldError] = useState<string>()

  function handleSubmit(form: FormData) {
    const email = textField(form, 'email').trim()
    const found = emailError(email)
    setFieldError(found)
    if (found) {
      onInvalid()
      return
    }
    onSubmit(email)
  }

  return (
    <AuthForm
      submitLabel={submitLabel}
      pendingLabel={pendingLabel}
      pending={pending}
      onSubmit={handleSubmit}
    >
      <Field
        label="Email"
        name="email"
        type="email"
        autoComplete="email"
        maxLength={254}
        defaultValue={defaultEmail}
        error={fieldError}
      />
      {error && <FormMessage tone="bad">{failureMessage(error)}</FormMessage>}
    </AuthForm>
  )
}
