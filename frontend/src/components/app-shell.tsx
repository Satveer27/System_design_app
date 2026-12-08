import { CircleDot } from 'lucide-react'
import type { ComponentProps } from 'react'
import { Link, NavLink, Outlet } from 'react-router'

import { NAV_LINKS, NavMenu } from '@/components/nav-menu'
import { AccountMenu } from '@/features/auth/account-menu'
import { cn, FOCUS_RING } from '@/lib/utils'

export const REPOSITORY_URL = 'https://github.com/Satveer27/System_design_app'

export function PageContainer({ className, ...props }: ComponentProps<'div'>) {
  return (
    <div
      className={cn('mx-auto w-full max-w-[1100px] px-[clamp(20px,4vw,32px)]', className)}
      {...props}
    />
  )
}

function SiteHeader() {
  return (
    <header className="sticky top-0 z-50 border-b border-border/70 bg-background/80 backdrop-blur-xl backdrop-saturate-[1.8]">
      <nav aria-label="Main">
        <PageContainer className="@container flex h-14 items-center justify-between gap-2 sm:gap-6">
          <Link to="/" className={cn('flex min-h-11 items-center gap-2 rounded-sm', FOCUS_RING)}>
            <CircleDot aria-hidden className="size-[22px]" />
            <span className="text-[15px] font-semibold tracking-tight whitespace-nowrap @max-[300px]:sr-only">
              FPL Analytics
            </span>
          </Link>
          <div className="flex items-center gap-6 @max-[748px]:hidden">
            {NAV_LINKS.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                className={cn(
                  'inline-flex min-h-11 items-center rounded-sm text-[13px] text-muted-foreground transition-colors hover:text-foreground aria-[current=page]:text-foreground',
                  FOCUS_RING,
                )}
              >
                {link.label}
              </NavLink>
            ))}
          </div>
          <div className="flex items-center gap-3 sm:gap-4 @max-[400px]:gap-2">
            <AccountMenu />
            <Link
              to="/#start"
              className={cn(
                'relative inline-flex h-8 items-center after:absolute after:-inset-y-1.5 after:inset-x-0 rounded-full bg-primary px-4 text-[13px] font-medium whitespace-nowrap text-primary-foreground transition-opacity hover:opacity-85 @max-[400px]:px-3',
                FOCUS_RING,
              )}
            >
              <span>
                Load <span className="@max-[400px]:hidden">my </span>squad
              </span>
            </Link>
            <NavMenu className="@min-[748px]:hidden" />
          </div>
        </PageContainer>
      </nav>
    </header>
  )
}

const FOOTER_LINK_CLASS = cn('rounded-sm underline-offset-4 hover:underline', FOCUS_RING)

function SiteFooter() {
  return (
    <footer className="bg-background-alt pb-12 text-[13px] text-muted-foreground">
      <PageContainer>
        <div className="flex flex-wrap justify-between gap-x-8 gap-y-4 border-t pt-6">
          <span>
            Data from Fantasy Premier League. Not affiliated with or endorsed by the Premier League.
          </span>
          <nav aria-label="Footer" className="flex gap-6">
            <Link to="/privacy" className={FOOTER_LINK_CLASS}>
              Privacy
            </Link>
            <a href={REPOSITORY_URL} className={FOOTER_LINK_CLASS}>
              GitHub
            </a>
          </nav>
        </div>
      </PageContainer>
    </footer>
  )
}

export function AppShell() {
  return (
    <div className="flex min-h-dvh flex-col overflow-x-clip">
      <a
        href="#main"
        className={cn(
          'fixed top-2 left-2 z-[100] -translate-y-20 rounded-full bg-primary px-4 py-2 text-[13px] font-medium text-primary-foreground focus:translate-y-0',
          FOCUS_RING,
        )}
      >
        Skip to content
      </a>
      <SiteHeader />
      <main id="main" tabIndex={-1} className="flex-1 outline-none">
        <Outlet />
      </main>
      <SiteFooter />
    </div>
  )
}
