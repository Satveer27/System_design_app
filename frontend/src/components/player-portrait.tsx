import type { components } from '@/api/schema'
import { cn } from '@/lib/utils'

type Position = components['schemas']['PositionCode']

const SHIRT_FILL: Record<Position, string> = {
  GK: 'fill-shade-gk',
  DEF: 'fill-shade-def',
  MID: 'fill-shade-mid',
  FWD: 'fill-shade-fwd',
}

/** Abstract player silhouette with the shirt in the shade of the player's position. */
export function PlayerPortrait({ position, className }: { position: Position; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        'block h-[38px] w-[28px] shrink-0 overflow-hidden rounded-[6px]',
        'bg-[radial-gradient(ellipse_75%_55%_at_50%_30%,var(--surface-3)_0%,var(--surface)_58%,var(--bg)_100%)]',
        className,
      )}
    >
      <svg viewBox="0 0 220 300" className="block size-full">
        <ellipse cx="110" cy="96" rx="34" ry="40" className="fill-background" fillOpacity={0.88} />
        <path d="M95 128 L125 128 L128 162 L92 162 Z" className="fill-background" fillOpacity={0.88} />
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
    </span>
  )
}
