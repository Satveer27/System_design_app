import { PageContainer } from '@/components/app-shell'
import { ErrorState } from '@/components/states'

export function RouteErrorPage() {
  return (
    <PageContainer className="py-12">
      <title>Page failed to load · FPL Analytics</title>
      <h1 className="sr-only">Page failed to load</h1>
      <ErrorState message="This page failed to load." onRetry={() => window.location.reload()} />
    </PageContainer>
  )
}
