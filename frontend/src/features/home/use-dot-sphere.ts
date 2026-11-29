import { useEffect, useRef } from 'react'

const DOT_COUNT = 760
const GOLDEN_ANGLE = 2.399963
const TILT = 0.4

/** Points spread evenly over a unit sphere. */
const points = Array.from({ length: DOT_COUNT }, (_, index) => {
  const y = 1 - (index / (DOT_COUNT - 1)) * 2
  const radius = Math.sqrt(Math.max(0, 1 - y * y))
  const angle = index * GOLDEN_ANGLE
  return [Math.cos(angle) * radius, y, Math.sin(angle) * radius] as const
})

function drawSphere(canvas: HTMLCanvasElement, rotation: number) {
  const context = canvas.getContext('2d')
  if (!context) return

  const { clientWidth: width, clientHeight: height } = canvas
  const scale = Math.min(2, window.devicePixelRatio)
  canvas.width = width * scale
  canvas.height = height * scale
  context.scale(scale, scale)
  context.fillStyle = getComputedStyle(canvas).color

  const radius = Math.min(width * 0.42, height * 0.62)
  for (const [x, y, z] of points) {
    const turnedX = x * Math.cos(rotation) + z * Math.sin(rotation)
    const turnedZ = -x * Math.sin(rotation) + z * Math.cos(rotation)
    const tiltedY = y * Math.cos(TILT) - turnedZ * Math.sin(TILT)
    const depth = y * Math.sin(TILT) + turnedZ * Math.cos(TILT)
    const size = depth > 0 ? 1.8 : 1.1

    context.globalAlpha = depth > 0 ? 0.06 + 0.24 * depth : 0.03 + 0.04 * (1 + depth)
    context.fillRect(
      width / 2 + turnedX * radius - size / 2,
      height / 2 + tiltedY * radius - size / 2,
      size,
      size,
    )
  }
}

/** A canvas ref that shows a dotted sphere, turning with time and scroll. */
export function useDotSphere() {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let frame = 0

    const draw = (time: number) => {
      drawSphere(canvas, time * 0.00011 + window.scrollY * 0.00035)
      if (!still) frame = requestAnimationFrame(draw)
    }

    frame = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(frame)
  }, [])

  return ref
}
