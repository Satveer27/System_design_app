const DATE_FORMAT = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

/** When the page's FPL data was last synced, from the API's `data_updated_at`. */
export function LastUpdated({ at }: { at: string | null }) {
  if (at === null) {
    return <p className="text-xs text-muted-foreground">Not synced with FPL yet.</p>
  }

  return (
    <p className="text-xs text-muted-foreground">
      Updated <time dateTime={at}>{DATE_FORMAT.format(new Date(at))}</time>
    </p>
  )
}
