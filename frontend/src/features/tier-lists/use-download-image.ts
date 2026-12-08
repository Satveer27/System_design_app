import { useMutation } from '@tanstack/react-query'
import { toast } from 'sonner'

import { downloadTierListImage } from './tier-list-image'

/** Saves a Tier List as a PNG image. A failure says so in a toast. */
export function useDownloadImage() {
  return useMutation({
    mutationFn: downloadTierListImage,
    onError: () => toast.error('The image could not be made. Try again.'),
  })
}
