import type { components } from '@/api/schema'
import { playerPhotoUrl } from '@/lib/images'
import { SILHOUETTE } from '@/lib/silhouette'
import { useImage } from '@/lib/use-image'
import { cn } from '@/lib/utils'

type Position = components['schemas']['PositionCode']

const SHIRT_FILL: Record<Position, string> = {
  GK: 'fill-shade-gk',
  DEF: 'fill-shade-def',
  MID: 'fill-shade-mid',
  FWD: 'fill-shade-fwd',
}

const SIZES = {
  sm: 'h-[34px] w-[25px] rounded-[6px]',
  md: 'h-[55px] w-10 rounded-[6px]',
  lg: 'h-[140px] w-[110px] rounded-2xl',
}

type PlayerPhotoProps = {
  code: number
  name: string
  position: Position
  /** Enlarges the photo around the head, for portraits too small to show the whole of it. */
  closeUp?: boolean
  loading?: 'lazy' | 'eager'
}

/** Abstract player silhouette with the shirt in the shade of the player's position. */
function Silhouette({ position }: { position: Position }) {
  return (
    <svg
      aria-hidden
      viewBox={`0 0 ${SILHOUETTE.width} ${SILHOUETTE.height}`}
      preserveAspectRatio="xMidYMin slice"
      className="block size-full"
    >
      <ellipse {...SILHOUETTE.head} className="fill-faint" />
      <path d={SILHOUETTE.neck} className="fill-faint" />
      <path d={SILHOUETTE.shirt} className={SHIRT_FILL[position]} />
      <path
        d={SILHOUETTE.collar}
        fill="none"
        className="stroke-background"
        strokeOpacity={SILHOUETTE.collarOpacity}
        strokeWidth={SILHOUETTE.collarWidth}
      />
    </svg>
  )
}

/**
 * The player's photo, filling its parent. The silhouette when `code` is 0 or the photo fails to
 * load.
 */
export function PlayerPhoto({
  code,
  name,
  position,
  closeUp = false,
  loading = 'lazy',
}: PlayerPhotoProps) {
  const photo = useImage(playerPhotoUrl(code))

  if (!photo.url) {
    return <Silhouette position={position} />
  }
  return (
    <img
      src={photo.url}
      alt={name}
      loading={loading}
      decoding="async"
      draggable={false}
      onError={photo.onError}
      className={cn(
        'block size-full object-cover object-top',
        closeUp && 'origin-top scale-150',
      )}
    />
  )
}

type PlayerPortraitProps = Omit<PlayerPhotoProps, 'closeUp'> & {
  size?: keyof typeof SIZES
  className?: string
}

/** The player's photo, or the silhouette, in a frame of a fixed size. */
export function PlayerPortrait({ size = 'sm', className, ...photo }: PlayerPortraitProps) {
  return (
    <span
      className={cn(
        'block shrink-0 overflow-hidden',
        'bg-[radial-gradient(ellipse_75%_55%_at_50%_30%,var(--surface-3)_0%,var(--surface)_58%,var(--bg)_100%)]',
        SIZES[size],
        className,
      )}
    >
      <PlayerPhoto {...photo} closeUp={size !== 'lg'} />
    </span>
  )
}
