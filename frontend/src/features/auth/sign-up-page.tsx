import { useState } from 'react'
import { Navigate } from 'react-router'

import { failureMessage, hasStatus } from '@/api/client'
import { Field, FormMessage, PasswordField, textField, TextLink } from '@/components/form'

import { AuthForm, AuthPage } from './auth-page'
import { useReturnTo, withReturnTo } from './return-to'
import { useSignUp } from './use-auth-mutations'
import { useIsSignedIn } from './use-session'
import {
  confirmPasswordError,
  emailError,
  type FieldErrors,
  hasErrors,
  LINK_LIFETIME,
  newPasswordError,
  usernameError,
} from './validation'

type SignUpField = 'email' | 'username' | 'password' | 'confirm'

const CONFLICT_STATUS = 409

/** The API's 409 as an error on the field it is about: the username or the email. */
function conflictErrors(error: Error | null): FieldErrors<SignUpField> {
  if (!hasStatus(error, CONFLICT_STATUS)) return {}
  const field = error.code === 'username_taken' ? 'username' : 'email'
  return { [field]: failureMessage(error) }
}

export function SignUpPage() {
  const returnTo = useReturnTo()
  const signUp = useSignUp()
  const signedIn = useIsSignedIn()
  const [errors, setErrors] = useState<FieldErrors<SignUpField>>({})
  const fieldErrors = { ...errors, ...conflictErrors(signUp.error) }
  const resendPath = withReturnTo('/resend-verification', returnTo)

  function handleSubmit(form: FormData) {
    const email = textField(form, 'email').trim()
    const username = textField(form, 'username').trim()
    const password = textField(form, 'password')
    const found = {
      email: emailError(email),
      username: usernameError(username),
      password: newPasswordError(password),
      confirm: confirmPasswordError(password, textField(form, 'confirm')),
    }
    setErrors(found)
    if (hasErrors(found)) {
      signUp.reset()
      return
    }
    signUp.mutate({
      email,
      username,
      password,
      return_to: withReturnTo('/email-verified', returnTo),
    })
  }

  if (signedIn) return <Navigate to={returnTo} replace />

  if (signUp.isSuccess) {
    return (
      <AuthPage
        title="Check your email"
        statement="Check your email."
        followUp="One link left to open."
        footer={
          <p>
            No email after two minutes?{' '}
            <TextLink to={resendPath} state={{ email: signUp.variables.email }}>
              Send it again
            </TextLink>
          </p>
        }
      >
        <FormMessage tone="ok">
          We sent a verification link to {signUp.variables.email}. It works once, for{' '}
          {LINK_LIFETIME}, and signs you in.
        </FormMessage>
      </AuthPage>
    )
  }

  return (
    <AuthPage
      title="Sign up"
      statement="Sign up."
      followUp="Keep your Plans."
      footer={
        <p>
          Have an account? <TextLink to={withReturnTo('/sign-in', returnTo)}>Sign in</TextLink>
        </p>
      }
    >
      <AuthForm
        submitLabel="Sign up"
        pendingLabel="Signing up…"
        pending={signUp.isPending}
        onSubmit={handleSubmit}
      >
        <Field
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          maxLength={254}
          error={fieldErrors.email}
        />
        <Field
          label="Username"
          name="username"
          autoComplete="nickname"
          maxLength={20}
          hint="3 to 20 letters, digits or underscores."
          error={fieldErrors.username}
        />
        <PasswordField
          label="Password"
          name="password"
          autoComplete="new-password"
          hint="At least 10 characters."
          error={fieldErrors.password}
        />
        <PasswordField
          label="Confirm password"
          name="confirm"
          autoComplete="new-password"
          error={fieldErrors.confirm}
        />
        {signUp.error && !hasStatus(signUp.error, CONFLICT_STATUS) && (
          <FormMessage tone="bad">{failureMessage(signUp.error)}</FormMessage>
        )}
      </AuthForm>
    </AuthPage>
  )
}
