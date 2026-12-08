import { Star } from 'lucide-react'
import { useRef, useState } from 'react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

import { SignInPrompt } from './sign-in-prompt'
import { type Favourite, useFavourite } from './use-favourites'

type FavouriteStarProps = {
  favourite: Favourite
  /** The player's or club's name, for the button's label and the failure toast. */
  name: string
  className?: string
}

/**
 * A star that adds a player or club to the user's Favourites or removes it. The star is filled
 * for a Favourite. Signed out, pressing it opens the sign-in prompt.
 */
export function FavouriteStar({ favourite, name, className }: FavouriteStarProps) {
  const { state, isFavourite, toggle, reload } = useFavourite(favourite, name)
  const [isAskingToSignIn, setIsAskingToSignIn] = useState(false)
  const starRef = useRef<HTMLButtonElement>(null)

  function handlePress() {
    if (state === 'signed-out') {
      setIsAskingToSignIn(true)
    } else if (state === 'failed') {
      toast.error('Your Favourites did not load. Loading them again.')
      reload()
    } else {
      toggle()
    }
  }

  return (
    <>
      <Button
        ref={starRef}
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-pressed={isFavourite}
        aria-label={`Favourite ${name}`}
        disabled={state === 'loading'}
        onClick={handlePress}
        className={cn(
          'relative text-muted-foreground after:absolute after:-inset-1.5 hover:text-foreground aria-pressed:text-foreground',
          className,
        )}
      >
        <Star aria-hidden className={cn('size-[18px]', isFavourite && 'fill-current')} />
      </Button>
      <SignInPrompt
        open={isAskingToSignIn}
        onOpenChange={setIsAskingToSignIn}
        openedBy={starRef}
      />
    </>
  )
}
