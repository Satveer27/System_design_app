import type { PlayerSummary } from '@/api/players'
import type { SharedTierList } from '@/api/tier-lists'
import { fittedText, wrappedText } from '@/lib/canvas-text'
import { SILHOUETTE } from '@/lib/silhouette'

/** Canvas pixels per unit of the layout below. */
const SCALE = 2
const WIDTH = 1200
const MARGIN = 48
const HEADER_GAP = 32
const TIER_GAP = 12
const TIER_PADDING = 16
const TIER_RADIUS = 20
const LABEL_WIDTH = 232
const LABEL_GAP = 16
const PLAYERS_PER_ROW = 10
const PLAYER = { width: 84, height: 99, rowGap: 12, nameWidth: 76 }
const PORTRAIT = { width: 40, height: 55, radius: 6 }

type ImagePlayer = Pick<PlayerSummary, 'web_name' | 'position'> & { club: { short_name: string } }
type TextStyle = { font: string; letterSpacing: string; colour: string; lineHeight: number }
type TierLayout = { labelLines: string[]; players: ImagePlayer[]; top: number; height: number }
type Layout = { titleLines: string[]; owner: string | null; tiers: TierLayout[]; height: number }

/** The value of a CSS custom property of the page. */
function cssValue(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

/** The page's colours and fonts, as the image uses them. */
function readStyle() {
  const sans = cssValue('--font-sans')
  const mono = cssValue('--font-mono')
  const text = cssValue('--text')
  const muted = cssValue('--text-muted')

  return {
    background: cssValue('--bg'),
    panel: cssValue('--surface'),
    border: cssValue('--border'),
    portrait: cssValue('--surface-3'),
    skin: cssValue('--text-faint'),
    shirts: {
      GK: cssValue('--shade-gk'),
      DEF: cssValue('--shade-def'),
      MID: cssValue('--shade-mid'),
      FWD: cssValue('--shade-fwd'),
    },
    title: { font: `600 34px ${sans}`, letterSpacing: '-1.36px', colour: text, lineHeight: 40 },
    owner: { font: `400 14px ${sans}`, letterSpacing: '0px', colour: muted, lineHeight: 24 },
    label: { font: `600 20px ${sans}`, letterSpacing: '-0.6px', colour: text, lineHeight: 26 },
    name: { font: `400 12px ${sans}`, letterSpacing: '0px', colour: text, lineHeight: 20 },
    club: { font: `400 11px ${mono}`, letterSpacing: '0px', colour: muted, lineHeight: 16 },
    note: { font: `400 12px ${sans}`, letterSpacing: '0px', colour: muted, lineHeight: 20 },
  }
}

type ImageStyle = ReturnType<typeof readStyle>

function applyTextStyle(context: CanvasRenderingContext2D, style: TextStyle) {
  context.font = style.font
  context.letterSpacing = style.letterSpacing
  context.fillStyle = style.colour
}

/** Draws the lines from `top` down, each centred on its line height. */
function drawLines(
  context: CanvasRenderingContext2D,
  style: TextStyle,
  lines: string[],
  x: number,
  top: number,
) {
  applyTextStyle(context, style)
  lines.forEach((line, index) => {
    context.fillText(line, x, top + (index + 0.5) * style.lineHeight)
  })
}

/** Where everything goes: the wrapped name, each tier's top and height, and the image's height. */
function layOut(
  context: CanvasRenderingContext2D,
  style: ImageStyle,
  tierList: SharedTierList,
): Layout {
  applyTextStyle(context, style.title)
  const titleLines = wrappedText(context, tierList.name, WIDTH - 2 * MARGIN)
  const ownerHeight = tierList.owner_username === null ? 0 : style.owner.lineHeight
  let top = MARGIN + titleLines.length * style.title.lineHeight + ownerHeight + HEADER_GAP

  applyTextStyle(context, style.label)
  const tiers = tierList.tiers.map((tier) => {
    const labelLines = wrappedText(context, tier.label, LABEL_WIDTH - LABEL_GAP)
    const rows = Math.ceil(tier.players.length / PLAYERS_PER_ROW)
    const playersHeight =
      rows === 0 ? style.note.lineHeight : rows * PLAYER.height + (rows - 1) * PLAYER.rowGap
    const labelHeight = labelLines.length * style.label.lineHeight
    const height = Math.max(playersHeight, labelHeight) + 2 * TIER_PADDING
    const tierLayout = { labelLines, players: tier.players, top, height }
    top += height + TIER_GAP
    return tierLayout
  })
  const contentBottom = tiers.length === 0 ? top + style.note.lineHeight : top - TIER_GAP

  return { titleLines, owner: tierList.owner_username, tiers, height: contentBottom + MARGIN }
}

/** The silhouette in the shade of the position, in a frame the size of a token's portrait. */
function drawPortrait(
  context: CanvasRenderingContext2D,
  style: ImageStyle,
  position: ImagePlayer['position'],
  left: number,
  top: number,
) {
  const scale = Math.max(PORTRAIT.width / SILHOUETTE.width, PORTRAIT.height / SILHOUETTE.height)
  const { cx, cy, rx, ry } = SILHOUETTE.head

  context.save()
  context.beginPath()
  context.roundRect(left, top, PORTRAIT.width, PORTRAIT.height, PORTRAIT.radius)
  context.clip()
  context.fillStyle = style.portrait
  context.fillRect(left, top, PORTRAIT.width, PORTRAIT.height)
  context.translate(left + (PORTRAIT.width - SILHOUETTE.width * scale) / 2, top)
  context.scale(scale, scale)
  context.fillStyle = style.skin
  context.beginPath()
  context.ellipse(cx, cy, rx, ry, 0, 0, 2 * Math.PI)
  context.fill()
  context.fill(new Path2D(SILHOUETTE.neck))
  context.fillStyle = style.shirts[position]
  context.fill(new Path2D(SILHOUETTE.shirt))
  context.strokeStyle = style.background
  context.globalAlpha = SILHOUETTE.collarOpacity
  context.lineWidth = SILHOUETTE.collarWidth
  context.stroke(new Path2D(SILHOUETTE.collar))
  context.restore()
}

/** A player: his silhouette over his name and his club's code, centred in his place. */
function drawPlayer(
  context: CanvasRenderingContext2D,
  style: ImageStyle,
  player: ImagePlayer,
  left: number,
  top: number,
) {
  const centre = left + PLAYER.width / 2
  const nameTop = top + PORTRAIT.height + 4

  drawPortrait(context, style, player.position, centre - PORTRAIT.width / 2, top)
  context.textAlign = 'center'
  applyTextStyle(context, style.name)
  const name = fittedText(context, player.web_name, PLAYER.nameWidth)
  drawLines(context, style.name, [name], centre, nameTop)
  drawLines(context, style.club, [player.club.short_name], centre, nameTop + style.name.lineHeight)
  context.textAlign = 'left'
}

/** A tier: its panel, its name on the left and its players in rows of ten on the right. */
function drawTier(context: CanvasRenderingContext2D, style: ImageStyle, tier: TierLayout) {
  const contentLeft = MARGIN + TIER_PADDING
  const contentTop = tier.top + TIER_PADDING
  const playersLeft = contentLeft + LABEL_WIDTH

  context.beginPath()
  context.roundRect(
    MARGIN + 0.5,
    tier.top + 0.5,
    WIDTH - 2 * MARGIN - 1,
    tier.height - 1,
    TIER_RADIUS,
  )
  context.fillStyle = style.panel
  context.fill()
  context.strokeStyle = style.border
  context.lineWidth = 1
  context.stroke()
  drawLines(context, style.label, tier.labelLines, contentLeft, contentTop)
  if (tier.players.length === 0) {
    const noteTop = contentTop + (style.label.lineHeight - style.note.lineHeight) / 2
    drawLines(context, style.note, ['No players.'], playersLeft, noteTop)
  }
  tier.players.forEach((player, index) => {
    const column = index % PLAYERS_PER_ROW
    const row = Math.floor(index / PLAYERS_PER_ROW)
    drawPlayer(
      context,
      style,
      player,
      playersLeft + column * PLAYER.width,
      contentTop + row * (PLAYER.height + PLAYER.rowGap),
    )
  })
}

function draw(context: CanvasRenderingContext2D, style: ImageStyle, layout: Layout) {
  const ownerTop = MARGIN + layout.titleLines.length * style.title.lineHeight

  context.fillStyle = style.background
  context.fillRect(0, 0, WIDTH, layout.height)
  context.textBaseline = 'middle'
  drawLines(context, style.title, layout.titleLines, MARGIN, MARGIN)
  if (layout.owner !== null) {
    drawLines(context, style.owner, [`by ${layout.owner}`], MARGIN, ownerTop)
  }
  if (layout.tiers.length === 0) {
    const noteTop = layout.height - MARGIN - style.note.lineHeight
    drawLines(context, style.note, ['This Tier List has no tiers.'], MARGIN, noteTop)
  }
  layout.tiers.forEach((tier) => drawTier(context, style, tier))
}

/**
 * A canvas holding the Tier List as an image 1200 units wide: its name, its owner's username and
 * its tiers, with each player as a silhouette over his name and his club's code.
 */
async function drawTierList(tierList: SharedTierList): Promise<HTMLCanvasElement> {
  const style = readStyle()
  const textStyles = [style.title, style.owner, style.label, style.name, style.club, style.note]
  await Promise.all(textStyles.map(({ font }) => document.fonts.load(font)))

  const canvas = document.createElement('canvas')
  const context = canvas.getContext('2d')
  if (!context) {
    throw new Error('This browser cannot draw on a canvas')
  }
  const layout = layOut(context, style, tierList)
  canvas.width = WIDTH * SCALE
  canvas.height = layout.height * SCALE
  context.scale(SCALE, SCALE)
  draw(context, style, layout)
  return canvas
}

/** Draws the Tier List and saves it as a PNG file named after it. */
export async function downloadTierListImage(tierList: SharedTierList): Promise<void> {
  const canvas = await drawTierList(tierList)
  const image = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'))
  if (!image) {
    throw new Error('The canvas could not be saved as a PNG')
  }
  const url = URL.createObjectURL(image)
  const link = document.createElement('a')
  link.href = url
  link.download = `${tierList.name}.png`
  link.click()
  URL.revokeObjectURL(url)
}
