import { clubCrestUrl, type CrestSurface } from '@/lib/images'
import { useImage } from '@/lib/use-image'
import { cn } from '@/lib/utils'

export type CrestClub = { code: number; short_name: string; name?: string }

type ClubCrestProps = {
  club: CrestClub
  /** The surface the crest sits on, which picks the crest drawn for it. */
  surface?: CrestSurface
  className?: string
  /** Classes for the crest's box, 16px square unless given a size. */
  crestClassName?: string
}

/**
 * The club's crest beside its three-letter code. The crest's box stays empty when `code` is 0 or
 * the crest fails to load.
 */
export function ClubCrest({ club, surface = 'dark', className, crestClassName }: ClubCrestProps) {
  const crest = useImage(clubCrestUrl(club.code, surface))

  return (
    <span className={cn('inline-flex items-center gap-1.5 align-bottom', className)}>
      <span className={cn('block size-4 shrink-0', crestClassName)}>
        {crest.url && (
          <img
            src={crest.url}
            alt={club.name ?? ''}
            loading="lazy"
            referrerPolicy="no-referrer"
            decoding="async"
            onError={crest.onError}
            className="block size-full object-contain"
          />
        )}
      </span>
      {club.short_name}
    </span>
  )
}
