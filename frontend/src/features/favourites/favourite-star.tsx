import { Star, StarOff } from 'lucide-react'
import type { MouseEvent } from 'react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

import { useAskToSignIn } from './sign-in-prompt'
import { type Favourite, useFavourite } from './use-favourites'

type FavouriteStarProps = {
  favourite: Favourite
  /** The player's or club's name, for the button's label and the failure toast. */
  name: string
  className?: string
}

/**
 * A star that adds a player or club to the user's Favourites or removes it. The star is filled
 * for a Favourite. Signed out, pressing it opens the sign-in prompt. When the user's Favourites
 * failed to load it is a crossed-out star that loads them again.
 */
export function FavouriteStar({ favourite, name, className }: FavouriteStarProps) {
  const { state, isFavourite, toggle, reload } = useFavourite(favourite, name)
  const askToSignIn = useAskToSignIn()
  const isUnknown = state === 'failed'
  const Icon = isUnknown ? StarOff : Star

  function handlePress(event: MouseEvent<HTMLButtonElement>) {
    if (state === 'signed-out') {
      askToSignIn(event.currentTarget)
    } else if (isUnknown) {
      toast.error('Your Favourites did not load. Loading them again.')
      reload()
    } else {
      toggle()
    }
  }

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon-sm"
      aria-pressed={isUnknown ? undefined : isFavourite}
      aria-label={isUnknown ? 'Load your Favourites again' : `Favourite ${name}`}
      disabled={state === 'loading'}
      onClick={handlePress}
      className={cn(
        'relative text-muted-foreground after:absolute after:-inset-1.5 hover:text-foreground aria-pressed:text-foreground',
        className,
      )}
    >
      <Icon aria-hidden className={cn('size-[18px]', isFavourite && 'fill-current')} />
    </Button>
  )
}
