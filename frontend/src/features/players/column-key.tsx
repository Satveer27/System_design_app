import { cn } from '@/lib/utils'

import { FPL_SORT, type PlayerColumn } from './player-columns'

/** What each shortened heading among `columns` stands for. */
export function ColumnKey({ columns }: { columns: PlayerColumn[] }) {
  const shortened = columns.filter((column) => column.short !== column.full)

  return (
    <dl className="flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-muted-foreground">
      {shortened.map((column) => (
        <div key={column.sort} className="flex items-baseline gap-2">
          <dt
            className={cn(
              'font-mono text-[10px] tracking-[0.08em] uppercase',
              column.sort === FPL_SORT ? 'text-fpl' : 'text-foreground',
            )}
          >
            {column.short}
          </dt>
          <dd>{column.full}</dd>
        </div>
      ))}
    </dl>
  )
}
