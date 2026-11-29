# Design

The visual standard for the app. Read this before any UI work. The frontend reviewer checks screenshots against it; breaking it is blocking.

The source of the look is the maintainer's canvas "A2 · Player story in motion (dark)": <https://claude.ai/artifact/5ZG37gdik3DWghDwqyYveW>. **Dark theme only in v1.**

## Landing page

`src/features/home/canvas/` holds the canvas as exported: its template, CSS, data and logic. It is a visual prototype with its own header, footer and colour values, and is exempt from the tokens and readability rules until real data is connected.

## Shared pieces

Open `/styleguide` (development only). Add new shared pieces there.

| Need | Use |
| --- | --- |
| Tokens | `src/styles/tokens.css`, mapped in `src/index.css` |
| Header, footer, page width | `AppShell`, `PageContainer` in `src/components/app-shell.tsx` |
| Tiles and numbers | `BentoGrid`, `Tile`, `Metric` in `src/components/bento.tsx` |
| Availability and rule results | `StatusIndicator` |
| Loading, empty, error | `src/components/states.tsx` |
| Buttons, inputs, dialogs, menus, tooltips, toasts | `src/components/ui/` (shadcn) |

## Colour

| Token | Value | Use |
| --- | --- | --- |
| `--bg` | `#000000` | Page |
| `--bg-alt` | `#0A0A0B` | Alternate section bands and footer |
| `--surface` | `#121214` | Cards and inputs |
| `--surface-raised` | `#19191C` | Popovers, dialogs |
| `--border` | `#232327` | Borders |
| `--text` | `#F5F5F7` | Text |
| `--text-muted` | `#A1A1A6` | Secondary text |
| `--text-dim` | `#86868B` | Second half of large headlines |
| `--accent` | `#F5F5F7` | Primary buttons, with black text |
| `--link` | `#2997FF` | Focus rings and links |
| `--ok`, `--warn`, `--bad`, `--idle` | status | Meaning only, always with an icon or label |

The chrome is monochrome. Colour appears in the data: status, the pitch and FPL's figures. There is no aurora.

## Type and shape

- Geist for text, Geist Mono with tabular figures for numbers.
- Headlines: weight 600, tight tracking (-0.04em to -0.055em), line height 1 to 1.14, fluid size with `clamp`.
- Buttons and inputs in marketing sections are pills. Cards have 22px corners.

## Motion

- Motion follows the canvas: scroll-driven reveals and slow ambient drawings on the landing page.
- UI feedback takes 150ms. Tool screens have no decorative motion.
- `prefers-reduced-motion` shows the finished state with no animation.

## Layout

- Content is centred, max width 1100px.
- Every page works on phones without sideways scrolling.
