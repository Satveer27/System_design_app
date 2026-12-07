import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router'

import { PageContainer } from '@/components/app-shell'
import { BentoGrid, Tile } from '@/components/bento'
import { useSignedInUser } from '@/features/auth/require-user'
import { cn, FOCUS_RING } from '@/lib/utils'

import { DeleteAccount } from './delete-account'
import { TeamIdForm, UsernameForm } from './profile-forms'

export function AccountPage() {
  const user = useSignedInUser()

  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <header className="flex flex-col gap-2">
        <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
          Your account. <span className="text-subtle">Username and FPL team ID.</span>
        </h1>
        <p className="text-xs break-words text-muted-foreground">Signed in as {user.email}</p>
      </header>
      <BentoGrid>
        <Tile className="md:col-span-6">
          <UsernameForm user={user} />
        </Tile>
        <Tile className="md:col-span-6">
          <TeamIdForm user={user} />
        </Tile>
        <Tile title="Delete account" className="flex flex-col items-start gap-4">
          <p className="-mt-2 max-w-[60ch]">
            Deletes your account with its Plans, Tier Lists and Favourites. You confirm on the next
            step, where everything that goes is listed.
          </p>
          <DeleteAccount />
          <Link
            to="/privacy"
            className={cn(
              'inline-flex items-center gap-1 rounded-sm text-link underline-offset-4 hover:underline',
              FOCUS_RING,
            )}
          >
            What the site stores
            <ChevronRight aria-hidden className="size-4" />
          </Link>
        </Tile>
      </BentoGrid>
    </PageContainer>
  )
}
