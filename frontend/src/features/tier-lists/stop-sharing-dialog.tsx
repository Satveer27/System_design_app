import { Link2Off } from 'lucide-react'

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'

type StopSharingDialogProps = {
  open: boolean
  onConfirm: () => void
  onClose: () => void
  /** Places keyboard focus once the dialog has closed. */
  onClosed: () => void
}

/** Asks before the share link is turned off, and says the link does not come back. */
export function StopSharingDialog({ open, onConfirm, onClose, onClosed }: StopSharingDialogProps) {
  return (
    <AlertDialog open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <AlertDialogContent
        onCloseAutoFocus={(event) => {
          event.preventDefault()
          onClosed()
        }}
      >
        <AlertDialogHeader>
          <AlertDialogTitle>Stop sharing this Tier List?</AlertDialogTitle>
          <AlertDialogDescription>
            The link stops working for everyone who has it. Sharing again makes a new link, and
            this one never works again.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Keep sharing</AlertDialogCancel>
          <AlertDialogAction variant="destructive" onClick={onConfirm}>
            <Link2Off aria-hidden />
            Stop sharing
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
