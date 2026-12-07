# Design

The visual standard for FPL Analytics. Read this before any UI work. The frontend reviewer checks screenshots at 1440px and 375px against it; breaking it is blocking.

**Dark theme only in v1.** Don't build a light theme.

Reference design: board **A2 · Player story in motion (dark)** at <https://claude.ai/artifact/5ZG37gdik3DWghDwqyYveW> (fictional sample data).

## Style: dark editorial minimalism

Black pages, greyscale type, and the real product doing the explaining.

- **The product is the picture.** Show the pitch, the table, the tier list. No illustrations, stock photos, mascots or decorative icons.
- **Colour means something or it isn't there.** Everything is greyscale except status colours and FPL's numbers.
- **Numbers are loud, chrome is quiet.** Borders and labels recede; points, prices and verdicts are the brightest things on screen.
- **Two-beat headlines.** A white statement, then a grey follow-up: "Four tools. One deadline."
- **Honest by default.** FPL's number sits next to ours, and sample data says it's sample.
- **One primary action per screen.** Everything else is a text link, a ghost button or in a menu.

## Two modes

| Mode | Where | Feel |
| --- | --- | --- |
| Story | Landing page only | Big type, generous space, pinned scroll scenes, product shown inside window frames |
| Tool | Every other page | Dense, fast and functional. No window frames, no scroll scenes, short UI motion only |

## Colour tokens

Define in `src/styles/tokens.css`, the only place raw colour values live. The landing page prototype in `src/features/home/canvas/` may hold raw colour values until real data is connected.

| Token | Value | Use |
| --- | --- | --- |
| `--bg` | `#000000` | Page background |
| `--bg-alt` | `#0A0A0B` | Alternate landing section background |
| `--surface` | `#111113` | Panels, tiles, cards |
| `--surface-2` | `#19191C` | Panels inside a panel, inputs |
| `--surface-3` | `#26262A` | Bar tracks, stat cells, hover surface |
| `--raised` | `#1C1C1F` | Popovers, menus, selected table row |
| `--border` | `#2A2A2F` | Panel borders, chip outlines |
| `--border-strong` | `#2E2E33` | Popover and menu borders |
| `--divider` | `#232327` | Page dividers, table row lines |
| `--text` | `#F5F5F7` | Primary text |
| `--text-muted` | `#A1A1A6` | Secondary text, labels |
| `--text-subtle` | `#86868B` | Grey second half of headlines |
| `--text-faint` | `#6E6E73` | Table column headers only (below AA for body text) |
| `--primary` | `#F5F5F7` | Primary buttons, selected chips. Text on it is `#000000` |
| `--link` | `#2997FF` | Text links, focus ring |
| `--pitch` | `#16201A` | The pitch |

**Meaning only, never decoration:** `--ok` `#30D158` (rule passed, price rising, player added), `--warn` `#FFD60A` (fitness doubt), `--bad` `#FF453A` (rule broken, player out), `--fpl` `#64A8FF` (FPL's expected points, nothing else). Never show status by colour alone: pair it with an icon and a word.

**Data colours:** shirt shade by position GK `#636366`, DEF `#8E8E93`, MID `#C7C7CC`, FWD `#F5F5F7`. Fixture difficulty 1 to 2 `#E5E5EA`, 3 `#8E8E93` (both with dark text), 4 `#3A3A3F`, 5 `#232327` (both with light text).

**shadcn mapping:** background `--bg`, foreground `--text`, card `--surface`, popover `--raised`, primary `--primary` with black foreground, secondary and accent (hover surface) `--surface-3`, muted-foreground `--text-muted`, border and input `--border`, ring `--link`, destructive `--bad`.

## Typography

Geist for words, Geist Mono for numbers, prices, timers and table headers (Google Fonts: Geist 400, 500, 600; Geist Mono 400, 500). Numbers use `tabular-nums`. No bold paragraphs.

| Role | Size | Weight, tracking |
| --- | --- | --- |
| Landing hero headline | `clamp(46px, 6.4vw, 92px)` | 600, -0.055em |
| Landing section headline | `clamp(38px, 4.8vw, 68px)` | 600, -0.05em |
| Page title | 34px | 600, -0.04em |
| Panel title | 20px | 600, -0.03em |
| Big number (predicted points) | 58 to 96px | 600, -0.05em |
| Body and table cells | 14px | 400 |
| Dense UI (pitch, chips, popovers) | 12 to 13px | 400 to 500 |
| Labels and eyebrows | 12px, `--text-muted` | 500 |
| Table column headers | Geist Mono 10px, uppercase, 0.08em, `--text-faint` | 400 |
| Numbers and prices | Geist Mono 11 to 13px | 400 to 600 |

## Space, shape and depth

- Spacing scale: 4, 8, 12, 16, 24, 32, 48, 64, 96. shadcn's built-in padding stays as shipped.
- Radius: pills and chips `999px`; panels 20 to 24px; panels inside panels 16px; inputs 12px; pitch portraits and fixture chips 6px.
- 1px borders. No shadows except on floating things (popovers, menus, drag ghosts): `0 30px 60px -20px rgba(0, 0, 0, 0.75)`.
- No gradients except the grey radial behind player portraits.

## Layout

- Top bar: 56px, fixed, black. Wordmark left, links in the middle on desktop, one primary pill on the right.
- Content centred, max 1200px (landing product shots up to 1240px). Gutters `clamp(20px, 4vw, 40px)`.
- Breakpoint 900px: split layouts become one column, cards stack, pitch tokens narrow to 60px.
- Every page works on a 375px phone with no sideways scrolling. The Plan pitch and Tier List builder work by touch.
- Every page shows when its data was last updated (12px, `--text-muted`).

## Components

Build on shadcn/ui and Tailwind; don't hand-roll buttons, inputs, dialogs, menus, tooltips or toasts. Icons: `lucide-react`, 16 to 18px, stroke 2. Show every shared piece on `/styleguide` (development only).

| Component | Spec |
| --- | --- |
| Button, primary | 46 to 48px pill, `--primary`, black 15 to 16px text, weight 500 |
| Button, secondary | `--link` text link with a chevron, or a ghost button with `--border` |
| Panel | `--surface`, 1px `--border`, 20 to 24px radius, 24px padding (16px when dense) |
| Filter chip | 26 to 32px pill, `--border` outline, muted text. Selected: `--primary` fill, black text |
| Data table | Mono 10px caps header. Rows 44 to 50px with `--divider` lines; selected row `--raised`. Numbers right-aligned in mono |
| Player portrait | The player's real photo from the Premier League image server, built from the API's `code`. When `code` is 0 or the image fails to load: abstract silhouette in the position shade with the shirt number |
| Pitch token | Portrait 40 x 55px, name pill (`rgba(17,17,19,0.85)`, 12px), "7.4 pts" under it. Badges: white "C", green "IN", yellow "75%", red tint for out |
| Pitch | `--pitch` with faint 63px stripes and 16% white lines. Bench row below on `--surface-2` |
| Rule check row | Tick or cross icon, the rule, a mono value or "Problem". A failure explains itself: "4 players from LIV. The limit is three." |
| Stat cell | `--surface-3`, 10px radius, 10px label over a 15 to 17px value. FPL's value in `--fpl` |
| Fixture chip | Mono 10px, 6px radius, coloured by difficulty: "CHE H" |
| Comparison bars | 5 to 8px bars on a `--surface-3` track. Ours white, FPL blue, always labelled |
| Player popover | `--raised`, `--border-strong`, 20px radius: name, club, price, status, Form / FPL / Ours cells, next three fixtures, close button |
| States | Loading: skeleton panels. Empty: one sentence and one action. Error: what went wrong and a retry |

## Imagery

- Real player photos and club crests are used, loaded from the Premier League image server with the `code` the API returns for each player and club. The site does not store or serve them. A `code` of 0 means no image: show the silhouette or the three-letter club code.
- Clubs keep their three-letter code next to the crest.
- No kits or Premier League marks.
- Prices are FPL game prices (for example £9.4m).
- The footer says the data comes from Fantasy Premier League and the site isn't affiliated with or endorsed by the Premier League.

## Motion

Only animate what carries meaning: a number changing, a player moving, a rule passing or failing. Everything has a still fallback under `prefers-reduced-motion: reduce`.

| What | Duration and easing |
| --- | --- |
| Hover and press feedback | 150ms, ease |
| Popovers, panels, menus | 200 to 300ms, fade plus 10px rise, `cubic-bezier(0.2, 0.8, 0.1, 1)` |
| Player swap on the pitch | 400ms pop: scale 0.55 to 1.1 to 1 |
| Number roll | 1s, digits roll like an odometer, `cubic-bezier(0.2, 0.8, 0.1, 1)` |
| Rule check changing state | 300ms crossfade of colour and icon |

- Pitch tokens lift 3px on hover; a selected token gets a 2px white ring.
- Drag uses pointer events (mouse, pen, touch); the ghost follows the pointer and the drop target shows a ring. Keyboard path: select a player with Enter or Space, then select the target.
- Never re-sort a table while someone is reading it; filter changes fade rows over 200ms.
- Scroll scenes and ambient loops belong to the landing page only.

## Accessibility

- Real buttons and labelled inputs. Focus: 2px `--link` ring, 3px offset.
- Pitch tokens are buttons labelled with name, club, position and Prediction; a selected one reports `aria-pressed`.
- Drag and drop always has a keyboard path.
- Charts and bars have a text alternative or data table.
- Text meets WCAG AA on `--bg` and `--surface`; `--text-faint` is for column headers only.

## Copy

- Plain, short, a bit dry. Second person, British English. No em dashes, hype words or emoji.
- Use the glossary's terms: Prediction (ours), FPL's expected points or "FPL" (the baseline), Plan, Best Squad, Tier List, Scorecard, Favourite. The board's "FPL xP" and "Projected" labels mean "FPL" and "Predicted".
- Say the limits out loud: "Sample numbers.", "Arriving January.", "If FPL was closer, the Scorecard says so."
- Numbers come with units and context: "£99.7m", "Locked 1 hour before the deadline".

## Don't

- Gradient blobs, glows, glass panels, neon accents.
- Colour as decoration, or status shown by colour alone.
- Stock photos, 3D renders, mascots, kits or Premier League marks.
- Copying a reference site's content or signature visuals.
- Scroll scenes, ambient loops or motion over 300ms in tool pages (except number rolls and swaps).
- More than one primary button on a screen.

## References

Inspiration only, opened with Playwright. Never copy code, assets, text or exact designs: Apple product pages (type, restraint), clinia.com (opening on one person's data), serko.ai (one scene that transforms as you scroll), ecto.com and tack.im (the real product inside a window).
