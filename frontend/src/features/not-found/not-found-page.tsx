import { Link } from 'react-router'

import { PageContainer } from '@/components/app-shell'
import { EmptyState } from '@/components/states'
import { Button } from '@/components/ui/button'

export function NotFoundPage() {
  return (
    <PageContainer className="py-12">
      <title>Page not found · FPL Analytics</title>
      <h1 className="sr-only">Page not found</h1>
      <EmptyState
        message="There is no page at this address."
        action={
          <Button asChild>
            <Link to="/">Go to the home page</Link>
          </Button>
        }
      />
    </PageContainer>
  )
}
