import { useState } from 'react'

type LoadableImage = { url: string | null; onError: () => void }

/** The image URL until that image fails to load, then null. */
export function useImage(url: string | null): LoadableImage {
  const [failedUrl, setFailedUrl] = useState<string | null>(null)

  return {
    url: url === failedUrl ? null : url,
    onError: () => setFailedUrl(url),
  }
}
