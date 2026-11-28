import { PageContainer } from '@/components/app-shell'
import { ErrorState } from '@/components/states'

export function RouteErrorPage() {
  return (
    <PageContainer className="py-12">
      <ErrorState message="This page failed to load." onRetry={() => window.location.reload()} />
    </PageContainer>
  )
}
