import { createContext, type ReactNode, use, useRef, useState } from 'react'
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

/** Opens the sign-in prompt. `openedBy` gets keyboard focus when the prompt closes. */
type AskToSignIn = (openedBy: HTMLElement) => void

const AskToSignInContext = createContext<AskToSignIn | null>(null)

export function useAskToSignIn(): AskToSignIn {
  const askToSignIn = use(AskToSignInContext)
  if (!askToSignIn) {
    throw new Error('useAskToSignIn needs a SignInPromptProvider above it')
  }
  return askToSignIn
}

/**
 * Gives its children `useAskToSignIn` and renders the one dialog it opens. The dialog asks a
 * signed-out user to sign in or sign up, with links that return to this page. A change of page
 * closes it.
 */
export function SignInPromptProvider({ children }: { children: ReactNode }) {
  const location = useLocation()
  const [isOpen, setIsOpen] = useState(false)
  const [shownPage, setShownPage] = useState(location.key)
  const opener = useRef<HTMLElement>(null)
  const here = location.pathname + location.search

  if (shownPage !== location.key) {
    setShownPage(location.key)
    setIsOpen(false)
  }

  function askToSignIn(openedBy: HTMLElement) {
    opener.current = openedBy
    setIsOpen(true)
  }

  return (
    <AskToSignInContext value={askToSignIn}>
      {children}
      <Dialog open={isOpen} onOpenChange={setIsOpen}>
        <DialogContent
          className="sm:max-w-sm"
          onCloseAutoFocus={(event) => {
            event.preventDefault()
            opener.current?.focus()
          }}
        >
          <DialogHeader>
            <DialogTitle className="text-xl tracking-[-0.03em]">
              Sign in to keep Favourites.
            </DialogTitle>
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
    </AskToSignInContext>
  )
}
