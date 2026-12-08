/**
 * The text as lines no wider than `maxWidth` in the context's font. Lines break at spaces, and
 * inside a word that is wider than a line.
 */
export function wrappedText(
  context: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
): string[] {
  const fits = (candidate: string) => context.measureText(candidate.trimEnd()).width <= maxWidth
  const pieces = text.split(/(?<=\s)/).flatMap((word) => (fits(word) ? [word] : [...word]))
  const lines: string[] = []
  let line = ''
  for (const piece of pieces) {
    if (line !== '' && !fits(line + piece)) {
      lines.push(line.trim())
      line = ''
    }
    line += piece
  }
  return [...lines, line.trim()]
}

/** The text, cut short with an ellipsis when it is wider than `maxWidth` in the context's font. */
export function fittedText(
  context: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
): string {
  if (context.measureText(text).width <= maxWidth) {
    return text
  }
  let cut = text
  while (cut !== '' && context.measureText(`${cut}…`).width > maxWidth) {
    cut = cut.slice(0, -1)
  }
  return `${cut.trimEnd()}…`
}
