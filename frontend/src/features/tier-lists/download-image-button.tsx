import { Download } from 'lucide-react'

import type { SharedTierList } from '@/api/tier-lists'
import { Button } from '@/components/ui/button'

import { useDownloadImage } from './use-download-image'

/** A small button that is dimmed while it is `aria-disabled`, and 44px high under 640px. */
export const CONTROL_BUTTON = 'aria-disabled:opacity-50 max-sm:h-11'

/** Downloads the Tier List as a PNG image. */
export function DownloadImageButton({ tierList }: { tierList: SharedTierList }) {
  const download = useDownloadImage()

  return (
    <Button
      variant="secondary"
      size="sm"
      aria-disabled={download.isPending}
      className={CONTROL_BUTTON}
      onClick={() => !download.isPending && download.mutate(tierList)}
    >
      <Download aria-hidden />
      Download image
    </Button>
  )
}
