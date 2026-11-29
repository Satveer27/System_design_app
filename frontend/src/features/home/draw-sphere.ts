import type { DrawDots } from './use-dot-canvas'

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

/** A dotted sphere, turning with time and scroll. */
export const drawSphere: DrawDots = (context, { width, height }, time) => {
  const rotation = time * 0.00011 + window.scrollY * 0.00035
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
