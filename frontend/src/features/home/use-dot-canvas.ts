import { useEffect, useRef } from 'react'

export type DrawDots = (
  context: CanvasRenderingContext2D,
  size: { width: number; height: number },
  time: number,
) => void

/**
 * A canvas ref redrawn on every frame in the canvas's text colour. With reduced motion it is
 * drawn once.
 */
export function useDotCanvas(draw: DrawDots) {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current
    const context = canvas?.getContext('2d')
    if (!canvas || !context) return
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let frame = 0

    const render = (time: number) => {
      const { clientWidth: width, clientHeight: height } = canvas
      const scale = Math.min(2, window.devicePixelRatio)
      canvas.width = width * scale
      canvas.height = height * scale
      context.scale(scale, scale)
      context.fillStyle = getComputedStyle(canvas).color
      draw(context, { width, height }, time)
      if (!still) frame = requestAnimationFrame(render)
    }

    frame = requestAnimationFrame(render)
    return () => cancelAnimationFrame(frame)
  }, [draw])

  return ref
}
