import { useLocation } from 'react-router'

import { FormMessage, TextLink } from '@/components/form'

import { AuthPage } from './auth-page'
import { EmailLinkForm } from './email-link-form'
import { useReturnTo, withReturnTo } from './return-to'
import { useResendVerification } from './use-auth-mutations'
import { LINK_LIFETIME } from './validation'

export function ResendVerificationPage() {
  const location = useLocation()
  const returnTo = useReturnTo()
  const resend = useResendVerification()
  const linkState = location.state as { email?: string } | null

  return (
    <AuthPage
      title="Verify your email"
      statement="Verify your email."
      followUp="We'll send a new link."
      footer={
        <p>
          Already verified? <TextLink to={withReturnTo('/sign-in', returnTo)}>Sign in</TextLink>
        </p>
      }
    >
      {resend.isSuccess ? (
        <FormMessage tone="ok">
          If {resend.variables.email} has an account waiting to be verified, a new link is on its
          way. It works once, for {LINK_LIFETIME}, and signs you in.
        </FormMessage>
      ) : (
        <EmailLinkForm
          submitLabel="Send verification link"
          pendingLabel="Sending…"
          defaultEmail={linkState?.email}
          pending={resend.isPending}
          error={resend.error}
          onSubmit={(email) =>
            resend.mutate({ email, return_to: withReturnTo('/email-verified', returnTo) })
          }
          onInvalid={resend.reset}
        />
      )}
    </AuthPage>
  )
}
