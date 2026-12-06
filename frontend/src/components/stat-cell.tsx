import { cn } from '@/lib/utils'

type StatCellProps = { label: string; value: string | number; fpl?: boolean }

/** A small labelled number. `fpl` marks FPL's own expected points. */
export function StatCell({ label, value, fpl = false }: StatCellProps) {
  return (
    <div className="min-w-0 rounded-[10px] bg-secondary px-3 py-2.5">
      <div className={cn('truncate text-[10px] text-muted-foreground', fpl && 'text-fpl')}>
        {label}
      </div>
      <div
        className={cn(
          'mt-0.5 font-mono text-base font-medium tabular-nums',
          fpl && 'text-fpl',
        )}
      >
        {value}
      </div>
    </div>
  )
}
