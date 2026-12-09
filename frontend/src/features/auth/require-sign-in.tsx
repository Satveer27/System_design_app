import { Navigate, Outlet, useLocation, useOutletContext } from 'react-router'

import type { User } from '@/api/auth'
import { PageContainer } from '@/components/app-shell'
import { ErrorState, LoadingTiles, PageTitle } from '@/components/states'

import { withReturnTo } from './return-to'
import { useSession } from './use-session'

/** Renders the child route for a signed-in user and passes it the user. Anyone else is sent to sign in, with this page as the return path. */
export function RequireSignIn() {
  const session = useSession()
  const location = useLocation()

  if (session.isPending) {
    return (
      <PageContainer className="py-8">
        <PageTitle title="Loading" />
        <LoadingTiles />
      </PageContainer>
    )
  }
  if (session.isError) {
    return (
      <PageContainer className="py-12">
        <PageTitle title="Sign-in could not be checked" />
        <ErrorState
          message="We could not check whether you are signed in."
          onRetry={() => session.refetch()}
        />
      </PageContainer>
    )
  }
  if (!session.data.user) {
    return (
      <Navigate to={withReturnTo('/sign-in', location.pathname + location.search)} replace />
    )
  }
  return <Outlet context={session.data.user} />
}

/** The signed-in user, inside a route under `RequireSignIn`. */
export function useSignedInUser(): User {
  return useOutletContext<User>()
}
