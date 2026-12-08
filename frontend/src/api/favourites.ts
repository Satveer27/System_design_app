import { api, csrfHeader, unwrap } from './client'
import type { components } from './schema'

export type Favourites = components['schemas']['Favourites']
export type FavouritePlayer = Favourites['players'][number]
export type FavouriteClub = Favourites['clubs'][number]

/** The signed-in user's favourite players and clubs. */
export function fetchFavourites(): Promise<Favourites> {
  return unwrap(api.GET('/api/favourites'))
}

export async function addFavouritePlayer(playerId: number): Promise<void> {
  await unwrap(
    api.PUT('/api/favourites/players/{player_id}', {
      params: { path: { player_id: playerId }, header: await csrfHeader() },
    }),
  )
}

export async function removeFavouritePlayer(playerId: number): Promise<void> {
  await unwrap(
    api.DELETE('/api/favourites/players/{player_id}', {
      params: { path: { player_id: playerId }, header: await csrfHeader() },
    }),
  )
}

export async function addFavouriteClub(clubId: number): Promise<void> {
  await unwrap(
    api.PUT('/api/favourites/clubs/{club_id}', {
      params: { path: { club_id: clubId }, header: await csrfHeader() },
    }),
  )
}

export async function removeFavouriteClub(clubId: number): Promise<void> {
  await unwrap(
    api.DELETE('/api/favourites/clubs/{club_id}', {
      params: { path: { club_id: clubId }, header: await csrfHeader() },
    }),
  )
}
