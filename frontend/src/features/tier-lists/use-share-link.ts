import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { toast } from 'sonner'

import { failureReason } from '@/api/client'
import { startSharingTierList, stopSharingTierList, type TierList } from '@/api/tier-lists'
import { reloadSessionIfSignedOut } from '@/features/auth/use-session'

/** Copies the link to the clipboard and says in a toast whether that worked. */
async function copyLink(shareUrl: string) {
  try {
    await navigator.clipboard.writeText(shareUrl)
    toast.success('Link copied.')
  } catch {
    toast.error('The link could not be copied. Copy it from the field.')
  }
}

/**
 * The Tier List's share link, or null while it is not shared. Turning sharing on copies the new
 * link. A request that fails says so in a toast.
 */
export function useShareLink(tierList: TierList) {
  const queryClient = useQueryClient()
  const [shareUrl, setShareUrl] = useState(tierList.share_url)
  const isRequesting = useRef(false)

  function sayFailed(what: string, error: Error) {
    reloadSessionIfSignedOut(queryClient, error)
    toast.error(`${what} ${failureReason(error)}`)
  }

  const start = useMutation({
    mutationFn: () => startSharingTierList(tierList.id),
    onSuccess: ({ share_url }) => {
      setShareUrl(share_url)
      void copyLink(share_url)
    },
    onError: (error) => sayFailed('Sharing was not turned on.', error),
  })
  const stop = useMutation({
    mutationFn: () => stopSharingTierList(tierList.id),
    onSuccess: () => {
      setShareUrl(null)
      toast.success('Sharing is off. The link no longer works.')
    },
    onError: (error) => sayFailed('Sharing was not turned off.', error),
  })

  /** Sends one request at a time: a call made while another is running does nothing. */
  function sendOnce(mutation: typeof start | typeof stop) {
    if (isRequesting.current) {
      return
    }
    isRequesting.current = true
    mutation.mutate(undefined, { onSettled: () => (isRequesting.current = false) })
  }

  return {
    shareUrl,
    /** A request to turn sharing on or off is running. */
    isChanging: start.isPending || stop.isPending,
    startSharing: () => sendOnce(start),
    stopSharing: () => sendOnce(stop),
    copyLink,
  }
}
