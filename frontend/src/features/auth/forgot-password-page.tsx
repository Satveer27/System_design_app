import { FormMessage, TextLink } from '@/components/form'

import { AuthPage } from './auth-page'
import { EmailLinkForm } from './email-link-form'
import { useRequestPasswordReset } from './use-auth-mutations'
import { LINK_LIFETIME } from './validation'

export function ForgotPasswordPage() {
  const request = useRequestPasswordReset()

  return (
    <AuthPage
      title="Reset your password"
      statement="Forgot your password?"
      followUp="We'll email a link."
      footer={
        <p>
          Remembered it? <TextLink to="/sign-in">Sign in</TextLink>
        </p>
      }
    >
      {request.isSuccess ? (
        <FormMessage tone="ok">
          If {request.variables.email} has an account, a reset link is on its way. It works once,
          for {LINK_LIFETIME}.
        </FormMessage>
      ) : (
        <EmailLinkForm
          submitLabel="Send reset link"
          pendingLabel="Sending…"
          pending={request.isPending}
          error={request.error}
          onSubmit={(email) => request.mutate({ email })}
          onInvalid={request.reset}
        />
      )}
    </AuthPage>
  )
}
