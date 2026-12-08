import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import {
  addFavouriteClub,
  addFavouritePlayer,
  type FavouriteClub,
  type FavouritePlayer,
  type Favourites,
  fetchFavourites,
  removeFavouriteClub,
  removeFavouritePlayer,
} from '@/api/favourites'
import { reloadSessionIfSignedOut, useSession } from '@/features/auth/use-session'
import { failureMessage } from '@/features/auth/validation'

const FAVOURITES_KEY = ['favourites']

const REQUESTS = {
  players: { add: addFavouritePlayer, remove: removeFavouritePlayer },
  clubs: { add: addFavouriteClub, remove: removeFavouriteClub },
}

/** A player or club that can be a Favourite, with the list it belongs to. */
export type Favourite =
  | { kind: 'players'; item: FavouritePlayer }
  | { kind: 'clubs'; item: FavouriteClub }

/** `signed-out`: nobody is signed in. `loading` and `failed` describe the read of the user's Favourites. */
type FavouriteState = 'signed-out' | 'loading' | 'failed' | 'ready'

/** The query key of one user's Favourites, and that user's ID when someone is signed in. */
function useFavouritesKey() {
  const userId = useSession().data?.user?.id
  return { key: [...FAVOURITES_KEY, userId], userId }
}

/** The signed-in user's Favourites. Nothing is requested while nobody is signed in. */
export function useFavourites() {
  const { key, userId } = useFavouritesKey()
  return useQuery({ queryKey: key, queryFn: fetchFavourites, enabled: userId !== undefined })
}

/** `favourites` with the item added or removed. Each list stays in ID order, the order the API returns. */
function withFavourite(
  favourites: Favourites,
  { kind, item }: Favourite,
  isFavourite: boolean,
): Favourites {
  const others = favourites[kind].filter((other) => other.id !== item.id)
  const list = isFavourite ? [...others, item].sort((a, b) => a.id - b.id) : others
  return { ...favourites, [kind]: list }
}

/**
 * Adds `favourite` to the user's Favourites or removes it. The cached list changes before the
 * request is sent. A failed request changes it back and says so in a toast naming `name`.
 */
function useSetFavourite(favourite: Favourite, name: string) {
  const queryClient = useQueryClient()
  const { key } = useFavouritesKey()

  function setCached(isFavourite: boolean) {
    queryClient.setQueryData<Favourites>(
      key,
      (favourites) => favourites && withFavourite(favourites, favourite, isFavourite),
    )
  }

  return useMutation({
    mutationKey: FAVOURITES_KEY,
    mutationFn: (isFavourite: boolean) =>
      REQUESTS[favourite.kind][isFavourite ? 'add' : 'remove'](favourite.item.id),
    onMutate: async (isFavourite) => {
      await queryClient.cancelQueries({ queryKey: key })
      setCached(isFavourite)
    },
    onError: (error, isFavourite) => {
      setCached(!isFavourite)
      const outcome = isFavourite ? 'was not added to' : 'is still in'
      toast.error(`${name} ${outcome} your Favourites. ${failureMessage(error)}`)
      reloadSessionIfSignedOut(queryClient, error)
    },
    onSettled: () => {
      const isLastChange = queryClient.isMutating({ mutationKey: FAVOURITES_KEY }) === 1
      return isLastChange ? queryClient.invalidateQueries({ queryKey: key }) : undefined
    },
  })
}

function favouriteState(
  session: ReturnType<typeof useSession>,
  favourites: ReturnType<typeof useFavourites>,
): FavouriteState {
  if (session.isPending) return 'loading'
  if (!session.data?.user) return 'signed-out'
  if (favourites.data) return 'ready'
  return favourites.isError ? 'failed' : 'loading'
}

/** Whether `favourite` is one of the user's Favourites, with the functions a star needs to change it. */
export function useFavourite(favourite: Favourite, name: string) {
  const session = useSession()
  const favourites = useFavourites()
  const change = useSetFavourite(favourite, name)
  const isFavourite =
    favourites.data?.[favourite.kind].some((other) => other.id === favourite.item.id) ?? false

  return {
    state: favouriteState(session, favourites),
    isFavourite,
    /** Flips the Favourite. Does nothing while an earlier flip of this star is being saved. */
    toggle: () => {
      if (!change.isPending) change.mutate(!isFavourite)
    },
    reload: () => void favourites.refetch(),
  }
}
