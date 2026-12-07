const IMAGE_SERVER = 'https://resources.premierleague.com/premierleague25'

export type CrestSurface = 'dark' | 'light'

const CREST_FOLDERS: Record<CrestSurface, string> = { dark: 'badges-alt', light: 'badges' }

/** The player's photo on the Premier League image server, or null when `code` is 0. */
export function playerPhotoUrl(code: number): string | null {
  return code === 0 ? null : `${IMAGE_SERVER}/photos/players/110x140/${code}.png`
}

/** The club's crest as drawn for a dark or a light surface, or null when `code` is 0. */
export function clubCrestUrl(code: number, surface: CrestSurface = 'dark'): string | null {
  return code === 0 ? null : `${IMAGE_SERVER}/${CREST_FOLDERS[surface]}/${code}.svg`
}
