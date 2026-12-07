import { ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { PageContainer, REPOSITORY_URL } from '@/components/app-shell'
import { BentoGrid, Tile } from '@/components/bento'
import { cn, FOCUS_RING } from '@/lib/utils'

const LINK_CLASS = cn('rounded-sm text-link underline-offset-4 hover:underline', FOCUS_RING)

function Section({
  title,
  className,
  children,
}: {
  title: string
  className: string
  children: ReactNode
}) {
  return (
    <Tile className={cn('flex flex-col gap-4', className)}>
      <h2 className="text-xl font-semibold tracking-[-0.03em]">{title}</h2>
      {children}
    </Tile>
  )
}

function BulletList({ children }: { children: ReactNode }) {
  return <ul className="flex list-disc flex-col gap-2 pl-5 marker:text-faint">{children}</ul>
}

function CookieName({ children }: { children: string }) {
  return <code className="font-mono text-[13px]">{children}</code>
}

export function PrivacyPage() {
  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <header className="flex flex-col gap-2">
        <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
          Privacy. <span className="text-subtle">What the site stores, and how to delete it.</span>
        </h1>
        <p className="text-xs text-muted-foreground">
          Last changed <time dateTime="2026-12-07">7 Dec 2026</time>
        </p>
      </header>
      <BentoGrid>
        <Section title="What is stored" className="md:col-span-7">
          <p>The analytics pages need no account. If you sign up, the site stores:</p>
          <BulletList>
            <li>Your email address, and whether you have confirmed it</li>
            <li>
              Your username. A Tier List you share shows it next to the list&apos;s name and tiers,
              and nothing else about you
            </li>
            <li>Your password as a bcrypt hash. The password itself is never stored</li>
            <li>The date you signed up</li>
            <li>Your FPL team ID if you link one, and the squads imported from FPL with it</li>
            <li>Your Plans, Tier Lists and Favourites</li>
          </BulletList>
          <p className="text-muted-foreground">
            An account whose email is still unconfirmed a week after sign-up is removed by a weekly
            clean-up. Sign-up and sign-in attempts are counted per IP address for up to 15 minutes
            to stop abuse. Links emailed to you are stored as hashes and expire after 15 minutes.
          </p>
        </Section>
        <Section title="How to delete it" className="md:col-span-5">
          <p>
            Open your account page and choose Delete account. You see the full list of what goes
            before you confirm.
          </p>
          <p>
            Everything in &quot;What is stored&quot; is deleted at once, links to Tier Lists you
            shared stop working, and you are signed out on every device. It cannot be undone.
          </p>
          <Link
            to="/account"
            className={cn('inline-flex items-center gap-1 self-start', LINK_CLASS)}
          >
            Go to your account
            <ChevronRight aria-hidden className="size-4" />
          </Link>
        </Section>
        <Section title="Cookies" className="md:col-span-6">
          <p>Two cookies, both needed for the site to work:</p>
          <BulletList>
            <li>
              <CookieName>session_id</CookieName> keeps you signed in for up to 30 days. Scripts on
              the page cannot read it
            </li>
            <li>
              <CookieName>visitor</CookieName> lasts 2 hours and holds a random token that protects
              forms from forged requests
            </li>
          </BulletList>
          <p>The site sets no advertising or analytics cookies.</p>
        </Section>
        <Section title="Who else receives it" className="md:col-span-6">
          <BulletList>
            <li>
              Resend sends the confirmation and password reset emails, so it receives your email
              address
            </li>
            <li>
              FPL receives your team ID when you link it, to check it exists and to import your
              squad
            </li>
            <li>
              The database is hosted on Amazon Web Services, the API on Oracle Cloud and the site on
              Vercel
            </li>
          </BulletList>
          <p>Your data is not sold and not used for advertising.</p>
          <p className="text-muted-foreground">
            Questions go to the project on{' '}
            <a href={REPOSITORY_URL} className={LINK_CLASS}>
              GitHub
            </a>
            .
          </p>
        </Section>
      </BentoGrid>
    </PageContainer>
  )
}
