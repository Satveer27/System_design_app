import { useState } from 'react'
import { useNavigate } from 'react-router'

import { failureMessage, hasCode } from '@/api/client'
import { FormMessage, PasswordField, textField } from '@/components/form'

import { AuthForm, AuthPage } from './auth-page'
import { PASSWORD_CHANGED_PATH } from './return-to'
import { useChangePassword } from './use-auth-mutations'
import { useSession } from './use-session'
import {
  confirmPasswordError,
  type FieldErrors,
  hasErrors,
  newPasswordError,
  requiredPasswordError,
} from './validation'

type ChangeField = 'current' | 'new' | 'confirm'

const WRONG_PASSWORD_CODE = 'wrong_current_password'

export function ChangePasswordPage() {
  const navigate = useNavigate()
  const change = useChangePassword()
  const email = useSession().data?.user?.email ?? ''
  const [errors, setErrors] = useState<FieldErrors<ChangeField>>({})
  const wrongCurrentPassword = hasCode(change.error, WRONG_PASSWORD_CODE)
    ? failureMessage(change.error)
    : undefined

  function handleSubmit(form: FormData) {
    const currentPassword = textField(form, 'current')
    const password = textField(form, 'new')
    const found = {
      current: requiredPasswordError(currentPassword),
      new: newPasswordError(password),
      confirm: confirmPasswordError(password, textField(form, 'confirm')),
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
        <PasswordField
          label="Current password"
          name="current"
          autoComplete="current-password"
          maxLength={128}
          error={wrongCurrentPassword ?? errors.current}
        />
        <PasswordField
          label="New password"
          name="new"
          autoComplete="new-password"
          hint="At least 10 characters."
          error={errors.new}
        />
        <PasswordField
          label="Confirm new password"
          name="confirm"
          autoComplete="new-password"
          error={errors.confirm}
        />
        {change.error && !wrongCurrentPassword && (
          <FormMessage tone="bad">{failureMessage(change.error)}</FormMessage>
        )}
      </AuthForm>
    </AuthPage>
  )
}
