import { useState } from 'react'
import { useNavigate } from 'react-router'

import { Field, FormMessage, textField } from '@/components/form'

import { AuthForm, AuthPage } from './auth-page'
import { PASSWORD_CHANGED_PATH } from './return-to'
import { useChangePassword } from './use-auth-mutations'
import { useSession } from './use-session'
import {
  failureMessage,
  type FieldErrors,
  hasErrors,
  hasStatus,
  newPasswordError,
  requiredPasswordError,
} from './validation'

type PasswordField = 'current' | 'new'

const WRONG_PASSWORD_STATUS = 400

export function ChangePasswordPage() {
  const navigate = useNavigate()
  const change = useChangePassword()
  const email = useSession().data?.user?.email ?? ''
  const [errors, setErrors] = useState<FieldErrors<PasswordField>>({})
  const wrongCurrentPassword = hasStatus(change.error, WRONG_PASSWORD_STATUS)
    ? failureMessage(change.error)
    : undefined

  function handleSubmit(form: FormData) {
    const currentPassword = textField(form, 'current')
    const password = textField(form, 'new')
    const found = {
      current: requiredPasswordError(currentPassword),
      new: newPasswordError(password),
    }
    setErrors(found)
    if (hasErrors(found)) {
      change.reset()
      return
    }
    change.mutate(
      { current_password: currentPassword, password },
      { onSuccess: () => navigate(PASSWORD_CHANGED_PATH, { replace: true }) },
    )
  }

  return (
    <AuthPage
      title="Change password"
      statement="Change your password."
      followUp="It signs you out everywhere."
    >
      <AuthForm
        submitLabel="Change password"
        pendingLabel="Saving…"
        pending={change.isPending}
        onSubmit={handleSubmit}
      >
        <input
          hidden
          readOnly
          type="email"
          name="username"
          autoComplete="username"
          value={email}
        />
        <Field
          label="Current password"
          name="current"
          type="password"
          autoComplete="current-password"
          maxLength={128}
          error={wrongCurrentPassword ?? errors.current}
        />
        <Field
          label="New password"
          name="new"
          type="password"
          autoComplete="new-password"
          hint="At least 10 characters."
          error={errors.new}
        />
        {change.error && !wrongCurrentPassword && (
          <FormMessage tone="bad">{failureMessage(change.error)}</FormMessage>
        )}
      </AuthForm>
    </AuthPage>
  )
}
