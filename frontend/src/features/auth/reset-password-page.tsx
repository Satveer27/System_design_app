import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { failureMessage, hasCode } from '@/api/client'
import { FormMessage, PasswordField, textField } from '@/components/form'
import { Button } from '@/components/ui/button'

import { AuthForm, AuthPage } from './auth-page'
import { PASSWORD_CHANGED_PATH } from './return-to'
import { useConfirmPasswordReset } from './use-auth-mutations'
import {
  confirmPasswordError,
  type FieldErrors,
  hasErrors,
  newPasswordError,
} from './validation'

const INVALID_LINK_CODE = 'invalid_reset_link'

function InvalidLinkPage({ openedWithoutToken = false }: { openedWithoutToken?: boolean }) {
  return (
    <AuthPage
      title="Reset your password"
      statement="This link does not work."
      followUp="Request a new one."
    >
      <FormMessage tone="bad">
        This reset link is invalid or has expired.
        {openedWithoutToken && ' If you reloaded this page, open the link in your email again.'}
      </FormMessage>
      <Button asChild>
        <Link to="/forgot-password">Request a new link</Link>
      </Button>
    </AuthPage>
  )
}

function NewPasswordPage({ token }: { token: string }) {
  const navigate = useNavigate()
  const confirm = useConfirmPasswordReset()
  const [errors, setErrors] = useState<FieldErrors<'password' | 'confirm'>>({})

  function handleSubmit(form: FormData) {
    const password = textField(form, 'password')
    const found = {
      password: newPasswordError(password),
      confirm: confirmPasswordError(password, textField(form, 'confirm')),
    }
    setErrors(found)
    if (hasErrors(found)) {
      confirm.reset()
      return
    }
    confirm.mutate(
      { token, password },
      { onSuccess: () => navigate(PASSWORD_CHANGED_PATH, { replace: true }) },
    )
  }

  if (hasCode(confirm.error, INVALID_LINK_CODE)) return <InvalidLinkPage />

  return (
    <AuthPage
      title="Reset your password"
      statement="Choose a new password."
      followUp="It signs you out everywhere."
    >
      <AuthForm
        submitLabel="Set new password"
        pendingLabel="Saving…"
        pending={confirm.isPending}
        onSubmit={handleSubmit}
      >
        <PasswordField
          label="New password"
          name="password"
          autoComplete="new-password"
          hint="At least 10 characters."
          error={errors.password}
        />
        <PasswordField
          label="Confirm new password"
          name="confirm"
          autoComplete="new-password"
          error={errors.confirm}
        />
        {confirm.error && <FormMessage tone="bad">{failureMessage(confirm.error)}</FormMessage>}
      </AuthForm>
    </AuthPage>
  )
}

/** The page a reset email links to: `?token=` carries the link's token, which is removed from the address once read. */
export function ResetPasswordPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const [token] = useState(() => params.get('token'))
  const hasQuery = params.toString() !== ''

  useEffect(() => {
    if (hasQuery) void navigate('/reset-password', { replace: true })
  }, [hasQuery, navigate])

  return token ? <NewPasswordPage token={token} /> : <InvalidLinkPage openedWithoutToken />
}
