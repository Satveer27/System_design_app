import type { DrawDots } from './use-dot-canvas'

const COLUMNS = 74
const ROWS = 28
const CAMERA_HEIGHT = 0.85

/** A rolling field of dots in perspective, moving with time and scroll. */
export const drawField: DrawDots = (context, { width, height }, time) => {
  const horizon = height * 0.47
  const phase = time * 0.00042 + window.scrollY * 0.0011

  for (let row = 0; row < ROWS; row++) {
    const z = 0.7 + row * 0.16
    const nearness = 1 - row / ROWS
    for (let column = 0; column < COLUMNS; column++) {
      const x = (column / (COLUMNS - 1) - 0.5) * 4.4
      const y = 0.17 * Math.sin(x * 2.1 + phase * 2.2 + z * 1.4) * Math.cos(z * 0.8 - phase)
      const screenX = width / 2 + (x / z) * width * 0.38
      const screenY = horizon + ((CAMERA_HEIGHT - y) / z) * height * 0.42
      const fade = Math.min(1, Math.max(0, (screenY - horizon) / (height * 0.1)))
      const size = Math.max(0.8, 2.1 / z)

      context.globalAlpha = nearness * 0.5 * fade
      context.fillRect(screenX - size / 2, screenY - size / 2, size, size)
    }
  }
}
