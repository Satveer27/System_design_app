import type { RefObject } from 'react'
import { Link, useLocation } from 'react-router'

import { TextLink } from '@/components/form'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { withReturnTo } from '@/features/auth/return-to'

type SignInPromptProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** The control that opened the dialog. It gets keyboard focus when the dialog closes. */
  openedBy: RefObject<HTMLElement | null>
}

/** A dialog that asks a signed-out user to sign in or sign up. Both links return to this page. */
export function SignInPrompt({ open, onOpenChange, openedBy }: SignInPromptProps) {
  const location = useLocation()
  const here = location.pathname + location.search

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="rounded-3xl border-border-strong shadow-(--shadow-float) sm:max-w-sm"
        onCloseAutoFocus={(event) => {
          event.preventDefault()
          openedBy.current?.focus()
        }}
      >
        <DialogHeader>
          <DialogTitle className="text-xl tracking-[-0.03em]">Sign in to keep Favourites.</DialogTitle>
          <DialogDescription>
            Favourites are saved to your account. Sign in, then press the star again.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter className="items-center sm:justify-between">
          <p className="text-[13px] text-muted-foreground">
            No account? <TextLink to={withReturnTo('/sign-up', here)}>Sign up</TextLink>
          </p>
          <Button asChild size="lg" className="max-sm:w-full">
            <Link to={withReturnTo('/sign-in', here)}>Sign in</Link>
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
