import { useState } from 'react'
import { Navigate, useNavigate, useSearchParams } from 'react-router'

import { failureMessage, hasCode, withFullStop } from '@/api/client'
import { Field, FormMessage, PasswordField, textField, TextLink } from '@/components/form'

import { AuthForm, AuthPage } from './auth-page'
import { useReturnTo, withReturnTo } from './return-to'
import { useSignIn } from './use-auth-mutations'
import { useIsSignedIn } from './use-session'
import {
  emailError,
  type FieldErrors,
  hasErrors,
  requiredPasswordError,
} from './validation'

const UNVERIFIED_CODE = 'email_not_verified'

export function SignInPage() {
  const [params] = useSearchParams()
  const returnTo = useReturnTo()
  const navigate = useNavigate()
  const signIn = useSignIn()
  const signedIn = useIsSignedIn()
  const [errors, setErrors] = useState<FieldErrors<'email' | 'password'>>({})

  function handleSubmit(form: FormData) {
    const email = textField(form, 'email').trim()
    const password = textField(form, 'password')
    const found = { email: emailError(email), password: requiredPasswordError(password) }
    setErrors(found)
    if (hasErrors(found)) {
      signIn.reset()
      return
    }
    signIn.mutate({ email, password }, { onSuccess: () => navigate(returnTo, { replace: true }) })
  }

  if (signedIn && signIn.isIdle) return <Navigate to={returnTo} replace />

  return (
    <AuthPage
      title="Sign in"
      statement="Sign in."
      followUp="Your Plans are waiting."
      footer={
        <>
          <p>
            No account? <TextLink to={withReturnTo('/sign-up', returnTo)}>Sign up</TextLink>
          </p>
          <p>
            <TextLink to="/forgot-password">Forgot your password?</TextLink>
          </p>
        </>
      }
    >
      {params.get('notice') === 'password_changed' && (
        <FormMessage tone="ok">Password changed. Sign in with your new password.</FormMessage>
      )}
      {params.get('error') === 'link_invalid' && (
        <FormMessage tone="bad">
          This link is invalid or has expired.{' '}
          <TextLink to={withReturnTo('/resend-verification', returnTo)}>Send a new link</TextLink>
        </FormMessage>
      )}
      <AuthForm
        submitLabel="Sign in"
        pendingLabel="Signing in…"
        pending={signIn.isPending}
        onSubmit={handleSubmit}
      >
        <Field
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          maxLength={254}
          error={errors.email}
        />
        <PasswordField
          label="Password"
          name="password"
          autoComplete="current-password"
          maxLength={128}
          error={errors.password}
        />
        {hasCode(signIn.error, UNVERIFIED_CODE) ? (
          <FormMessage tone="bad">
            {withFullStop(signIn.error.message)}{' '}
            <TextLink
              to={withReturnTo('/resend-verification', returnTo)}
              state={{ email: signIn.variables?.email }}
            >
              Send the verification email again
            </TextLink>
          </FormMessage>
        ) : (
          signIn.error && <FormMessage tone="bad">{failureMessage(signIn.error)}</FormMessage>
        )}
      </AuthForm>
    </AuthPage>
  )
}
