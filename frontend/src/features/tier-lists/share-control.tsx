import { Copy, Globe, Link2, Link2Off, Lock } from 'lucide-react'
import { useId, useRef, useState } from 'react'

import type { TierList } from '@/api/tier-lists'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

import { StopSharingDialog } from './stop-sharing-dialog'
import { useShareLink } from './use-share-link'

/**
 * Whether the Tier List is shared, in words, with the button that turns sharing on or off. While
 * it is shared the link is shown with a button that copies it. Under 640px the button that turns
 * sharing on or off is 44px high.
 */
export function ShareControl({ tierList }: { tierList: TierList }) {
  const share = useShareLink(tierList)
  const headingId = useId()
  const toggleRef = useRef<HTMLButtonElement>(null)
  const [isAskingToStop, setIsAskingToStop] = useState(false)
  const { shareUrl } = share
  const StatusIcon = shareUrl ? Globe : Lock
  const ToggleIcon = shareUrl ? Link2Off : Link2

  function toggleSharing() {
    if (share.isChanging) {
      return
    }
    if (shareUrl) {
      setIsAskingToStop(true)
    } else {
      share.startSharing()
    }
  }

  return (
    <section aria-labelledby={headingId} className="flex min-w-0 flex-col gap-2">
      <h2 id={headingId} className="text-xs leading-none font-medium text-muted-foreground">
        Share
      </h2>
      {shareUrl && (
        <div className="flex gap-2">
          <Input
            readOnly
            aria-label="Share link"
            value={shareUrl}
            className="font-mono text-xs md:text-xs"
            onFocus={(event) => event.target.select()}
          />
          <Button
            variant="secondary"
            className="h-11 px-4 text-sm"
            onClick={() => void share.copyLink(shareUrl)}
          >
            <Copy aria-hidden />
            Copy link
          </Button>
        </div>
      )}
      <p role="status" className="flex items-start gap-1.5 text-xs text-muted-foreground">
        <StatusIcon aria-hidden className="size-3.5 shrink-0" />
        {shareUrl
          ? 'Shared. Anyone with the link can see this Tier List and your username. They cannot change it.'
          : 'Not shared. Only you can see this Tier List.'}
      </p>
      <Button
        ref={toggleRef}
        variant="secondary"
        size="sm"
        aria-disabled={share.isChanging}
        className="self-start aria-disabled:opacity-50 max-sm:h-11"
        onClick={toggleSharing}
      >
        <ToggleIcon aria-hidden />
        {shareUrl ? 'Stop sharing' : 'Share and copy the link'}
      </Button>
      <StopSharingDialog
        open={isAskingToStop}
        onConfirm={share.stopSharing}
        onClose={() => setIsAskingToStop(false)}
        onClosed={() => toggleRef.current?.focus()}
      />
    </section>
  )
}
