import { Link } from 'react-router'

import { FormMessage } from '@/components/form'
import { Button } from '@/components/ui/button'

import { AuthPage } from './auth-page'
import { useReturnTo } from './return-to'
import { useSession } from './use-session'

/** Where a verification link lands a signed-in user: `?return_to=` is the page they signed up from. */
export function EmailVerifiedPage() {
  const returnTo = useReturnTo()
  const user = useSession().data?.user

  return (
    <AuthPage title="Email verified" statement="Email verified." followUp="You're signed in.">
      <FormMessage tone="ok">
        {user?.email} is confirmed. Your account is ready to save Plans, Tier Lists and Favourites.
      </FormMessage>
      <Button asChild>
        <Link to={returnTo}>Continue</Link>
      </Button>
    </AuthPage>
  )
}
