import { Navigate, Outlet, useLocation, useOutletContext } from 'react-router'

import type { User } from '@/api/session'
import { PageContainer } from '@/components/app-shell'
import { ErrorState, LoadingTiles } from '@/components/states'

import { useSession } from './use-session'

/** The sign-in address that returns to `returnTo` afterwards. */
function signInPath(returnTo: string): string {
  return `/sign-in?return_to=${encodeURIComponent(returnTo)}`
}

/** Renders its child routes for a signed-in user and sends a visitor to sign-in. */
export function RequireUser() {
  const { data, error, isPending, refetch } = useSession()
  const location = useLocation()

  if (isPending) {
    return (
      <PageContainer className="py-8">
        <LoadingTiles />
      </PageContainer>
    )
  }
  if (!data) {
    return (
      <PageContainer className="py-8">
        <ErrorState
          message={`Your account could not be loaded (${error.message}).`}
          onRetry={() => void refetch()}
        />
      </PageContainer>
    )
  }
  if (data.user === null) {
    return <Navigate to={signInPath(location.pathname + location.search)} replace />
  }
  return <Outlet context={data.user} />
}

/** The signed-in user, inside a route under `RequireUser`. */
export function useSignedInUser(): User {
  return useOutletContext<User>()
}
