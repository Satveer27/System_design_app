import { type Announcements, PointerSensor, useSensor, useSensors } from '@dnd-kit/core'

const DRAG_STARTS_AFTER_PX = 8

/** The ring of the place a dragged thing would be dropped on. */
export const DROP_RING = 'ring-2 ring-foreground/60'

const SAY_NOTHING = () => undefined

/** Drag announcements that say nothing. */
export const NO_ANNOUNCEMENTS: Announcements = {
  onDragStart: SAY_NOTHING,
  onDragOver: SAY_NOTHING,
  onDragEnd: SAY_NOTHING,
  onDragCancel: SAY_NOTHING,
}

/** A drag by mouse, pen or touch that starts once the pointer has moved 8px. */
export function usePointerDrag() {
  return useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: DRAG_STARTS_AFTER_PX } }),
  )
}
