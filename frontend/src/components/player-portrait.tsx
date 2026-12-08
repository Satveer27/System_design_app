import type { components } from '@/api/schema'
import { playerPhotoUrl } from '@/lib/images'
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
      viewBox="0 0 220 300"
      preserveAspectRatio="xMidYMin slice"
      className="block size-full"
    >
      <ellipse cx="110" cy="96" rx="34" ry="40" className="fill-faint" />
      <path d="M95 128 L125 128 L128 162 L92 162 Z" className="fill-faint" />
      <path
        d="M16 302 C16 214 56 168 110 168 C164 168 204 214 204 302 Z"
        className={SHIRT_FILL[position]}
      />
      <path
        d="M86 170 L110 196 L134 170"
        fill="none"
        className="stroke-background"
        strokeOpacity={0.45}
        strokeWidth={4}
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
      referrerPolicy="no-referrer"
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
