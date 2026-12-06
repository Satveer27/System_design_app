import { ArrowDown, ArrowUp, Minus } from 'lucide-react'

import { cn } from '@/lib/utils'

function places(count: number) {
  return count === 1 ? '1 place' : `${count} places`
}

function describe(movement: number, previousPosition: number | null) {
  if (previousPosition === null) return { Icon: Minus, color: 'text-muted-foreground', label: 'No earlier table' }
  if (movement > 0) return { Icon: ArrowUp, color: 'text-ok', label: `Up ${places(movement)}` }
  if (movement < 0) return { Icon: ArrowDown, color: 'text-bad', label: `Down ${places(-movement)}` }
  return { Icon: Minus, color: 'text-muted-foreground', label: 'No change' }
}

/** Places gained or lost since the previous finished gameweek, as an arrow and a number. */
export function MovementIndicator({
  movement,
  previousPosition,
}: {
  movement: number
  previousPosition: number | null
}) {
  const { Icon, color, label } = describe(movement, previousPosition)

  return (
    <span
      className={cn('inline-flex items-center gap-1 font-mono text-xs tabular-nums', color)}
      title={label}
    >
      <Icon aria-hidden className="size-3.5" />
      <span aria-hidden>{Math.abs(movement)}</span>
      <span className="sr-only">{label}</span>
    </span>
  )
}
