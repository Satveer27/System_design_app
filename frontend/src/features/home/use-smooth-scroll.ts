import { useLayoutEffect } from 'react'

/** Turns on smooth scrolling for the document while the calling page is mounted. */
export function useSmoothScroll() {
  useLayoutEffect(() => {
    document.documentElement.classList.add('smooth-scroll')
    return () => document.documentElement.classList.remove('smooth-scroll')
  }, [])
}
