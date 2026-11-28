import type { ComponentProps } from 'react'

import { cn } from '@/lib/utils'

export function BentoGrid({ className, ...props }: ComponentProps<'div'>) {
  return <div className={cn('grid grid-cols-12 gap-4', className)} {...props} />
}

type TileProps = ComponentProps<'section'> & { title?: string }

/** One bento tile. Spans the full row unless `className` sets a column span. */
export function Tile({ title, className, children, ...props }: TileProps) {
  return (
    <section
      className={cn('col-span-12 min-w-0 rounded-2xl border bg-card p-6', className)}
      {...props}
    >
      {title && <h3 className="mb-4 text-sm font-medium text-muted-foreground">{title}</h3>}
      {children}
    </section>
  )
}

export function Metric({ value, label }: { value: string | number; label: string }) {
  return (
    <div>
      <div className="font-mono text-5xl font-semibold tabular-nums">{value}</div>
      <div className="mt-1 text-xs text-muted-foreground">{label}</div>
    </div>
  )
}
