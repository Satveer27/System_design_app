import type { ComponentProps } from 'react'
import { Link, Outlet } from 'react-router'

import { cn } from '@/lib/utils'

export function PageContainer({ className, ...props }: ComponentProps<'div'>) {
  return <div className={cn('mx-auto w-full max-w-[1200px] px-4', className)} {...props} />
}

export function AppShell() {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b">
        <PageContainer className="flex h-12 items-center">
          <Link to="/" className="rounded-sm text-base font-semibold">
            FPL Analytics
          </Link>
        </PageContainer>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="mt-12 border-t py-6 text-xs text-muted-foreground">
        <PageContainer>
          A free, non-commercial site. Not affiliated with Fantasy Premier League or the Premier
          League.
        </PageContainer>
      </footer>
    </div>
  )
}
