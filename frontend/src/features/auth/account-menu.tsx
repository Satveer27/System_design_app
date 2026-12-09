import { LogIn } from 'lucide-react'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { failureMessage } from '@/api/client'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'
import { cn, FOCUS_RING } from '@/lib/utils'

import { useSignInPath } from './return-to'
import { useSignOut } from './use-auth-mutations'
import { useSession } from './use-session'

/** The top bar's account entry: a sign-in link, or the signed-in user's initial with a menu. */
export function AccountMenu() {
  const session = useSession()
  const signInPath = useSignInPath()
  const signOut = useSignOut()
  const user = session.data?.user

  if (session.isPending) {
    return <Skeleton role="status" aria-label="Loading your account" className="size-5 rounded-full" />
  }
  if (!user) {
    return (
      <Link
        to={signInPath}
        className={cn(
          'relative inline-flex min-h-11 min-w-8 items-center justify-center rounded-sm after:absolute after:-inset-x-1 after:inset-y-0 text-[13px] whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground',
          FOCUS_RING,
        )}
      >
        <LogIn aria-hidden className="size-[18px] @min-[431px]:hidden" />
        <span className="@max-[430px]:sr-only">Sign in</span>
      </Link>
    )
  }

  const name = user.username ?? user.email

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={`Account menu, signed in as ${name}`}
          className="relative after:absolute after:-inset-x-1 after:-inset-y-1.5 @max-[430px]:w-8"
        >
          <span
            aria-hidden
            className="grid size-5 place-items-center rounded-full bg-secondary text-[11px] text-foreground uppercase"
          >
            {name.charAt(0)}
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="z-70 min-w-48 rounded-2xl border-border-strong p-2 shadow-(--shadow-float)"
      >
        <DropdownMenuLabel className="max-w-[260px] truncate text-xs font-normal text-muted-foreground">
          Signed in as {name}
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link to="/favourites">Favourites</Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link to="/account">Your account</Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link to="/account/password">Change password</Link>
        </DropdownMenuItem>
        <DropdownMenuItem
          disabled={signOut.isPending}
          onSelect={() =>
            signOut.mutate(undefined, {
              onError: (error) => toast.error(`You are still signed in. ${failureMessage(error)}`),
            })
          }
        >
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
