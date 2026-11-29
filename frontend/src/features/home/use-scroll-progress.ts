import { useEffect, useRef } from 'react'

/**
 * Writes `--p`, from 0 to 1, on the element as it scrolls up the viewport. `length` scales the
 * scroll distance needed to reach 1. With reduced motion, `--p` stays at 1.
 */
export function useScrollProgress<T extends HTMLElement>(length: number) {
  const ref = useRef<T>(null)

  useEffect(() => {
    const element = ref.current
    if (!element || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    const update = () => {
      const travel = Math.min(window.innerHeight, 1000) * 0.8 * length
      const entered = window.innerHeight - element.getBoundingClientRect().top
      element.style.setProperty('--p', String(Math.min(1, Math.max(0, entered / travel))))
    }

    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [length])

  return ref
}
