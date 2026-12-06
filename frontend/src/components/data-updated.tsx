import { formatDateTime } from '@/lib/format'

/** When the page's FPL data was last synced. */
export function DataUpdated({ at }: { at: string | null }) {
  return (
    <p className="text-xs text-muted-foreground">
      {at ? `Data updated ${formatDateTime(at)}` : 'Data not synced yet'}
    </p>
  )
}
