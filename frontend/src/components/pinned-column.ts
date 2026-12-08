/** Table classes for separate borders, with the row lines drawn on the cells. */
export const SEPARATE_BORDERS =
  'border-separate border-spacing-0 [&_td]:border-divider [&_th]:border-b [&_th]:border-divider [&_tbody_tr:not(:last-child)_td]:border-b'

/**
 * Cell classes that pin the first column while the table scrolls sideways.
 * A 4px fill on its left covers the scroll container's edge.
 */
export const PINNED_FIRST_COLUMN = 'sticky left-0 z-10 bg-card shadow-[-4px_0_0_var(--surface)]'

/** Cell classes that pin the last column the same way, with the fill on its right. */
export const PINNED_LAST_COLUMN = 'sticky right-0 z-10 bg-card shadow-[4px_0_0_var(--surface)]'
