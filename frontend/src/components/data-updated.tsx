const UPDATED_FORMAT = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
  timeZoneName: 'short',
})

/** When the FPL data behind a page was last synced. */
export function DataUpdated({ at }: { at: string | null }) {
  return (
    <p className="text-xs text-muted-foreground">
      {at ? (
        <>
          Data updated <time dateTime={at}>{UPDATED_FORMAT.format(new Date(at))}</time>
        </>
      ) : (
        'Data has not been synced yet.'
      )}
    </p>
  )
}
