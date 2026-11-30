import { Check, Minus, TriangleAlert, X } from 'lucide-react'

import type { Status } from '@/lib/status'
import { cn } from '@/lib/utils'

const STYLES = {
  ok: { Icon: Check, color: 'text-ok' },
  warn: { Icon: TriangleAlert, color: 'text-warn' },
  bad: { Icon: X, color: 'text-bad' },
  idle: { Icon: Minus, color: 'text-muted-foreground' },
}

export function StatusIndicator({ status, label }: { status: Status; label: string }) {
  const { Icon, color } = STYLES[status]

  return (
    <span className={cn('inline-flex items-center gap-1 text-xs font-medium', color)}>
      <Icon aria-hidden className="size-3" />
      {label}
    </span>
  )
}
