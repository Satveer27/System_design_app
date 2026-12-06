import type { FormResult } from '@/api/clubs'
import { cn } from '@/lib/utils'

const RESULTS: Record<FormResult, { word: string; color: string }> = {
  W: { word: 'won', color: 'text-ok' },
  D: { word: 'drew', color: 'text-muted-foreground' },
  L: { word: 'lost', color: 'text-bad' },
}

/** A club's last results as W, D and L chips, oldest first. */
export function FormGuide({ form }: { form: FormResult[] }) {
  const label = `Last ${form.length}, oldest first: ${form.map((result) => RESULTS[result].word).join(', ')}`

  return (
    <span role="img" aria-label={label} className="inline-flex gap-1">
      {form.map((result, index) => (
        <span
          key={index}
          className={cn(
            'inline-flex size-5 items-center justify-center rounded-md bg-secondary font-mono text-[10px] font-medium',
            RESULTS[result].color,
          )}
        >
          {result}
        </span>
      ))}
    </span>
  )
}
