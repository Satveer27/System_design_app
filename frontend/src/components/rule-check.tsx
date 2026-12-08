import { Check, X } from 'lucide-react'

import { cn } from '@/lib/utils'

const ICON = 'absolute inset-0 size-4 transition-opacity duration-300 motion-reduce:transition-none'

type RuleCheckProps = {
  rule: string
  /** What the check found, in words. Empty when the rule passes. */
  problems: string[]
}

/** One rule as a list item: a tick and "OK", or a cross, "Problem" and each problem in words. */
export function RuleCheck({ rule, problems }: RuleCheckProps) {
  const failed = problems.length > 0

  return (
    <li className="flex gap-3 py-3">
      <span aria-hidden className="relative mt-0.5 size-4 shrink-0">
        <Check className={cn(ICON, 'text-ok', failed && 'opacity-0')} />
        <X className={cn(ICON, 'text-bad', !failed && 'opacity-0')} />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-3">
          <span className="text-[13px] font-medium">{rule}</span>
          <span
            className={cn(
              'font-mono text-xs transition-colors duration-300 motion-reduce:transition-none',
              failed ? 'text-bad' : 'text-muted-foreground',
            )}
          >
            {failed ? 'Problem' : 'OK'}
          </span>
        </div>
        {problems.map((problem) => (
          <p key={problem} className="mt-1 text-[13px] text-muted-foreground">
            {problem}
          </p>
        ))}
      </div>
    </li>
  )
}
