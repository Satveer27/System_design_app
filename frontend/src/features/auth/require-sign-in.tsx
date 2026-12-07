import { Navigate, Outlet, useLocation } from 'react-router'

import { PageContainer } from '@/components/app-shell'
import { ErrorState, LoadingTiles } from '@/components/states'

import { withReturnTo } from './return-to'
import { useSession } from './use-session'

/** Renders the child route for a signed-in user. Anyone else is sent to sign in, with this page as the return path. */
export function RequireSignIn() {
  const session = useSession()
  const location = useLocation()

  if (session.isPending) {
    return (
      <PageContainer className="py-8">
        <LoadingTiles />
      </PageContainer>
    )
  }
  if (session.isError) {
    return (
      <PageContainer className="py-12">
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
  return <Outlet />
}
