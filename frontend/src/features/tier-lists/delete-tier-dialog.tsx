import { Trash2 } from 'lucide-react'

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
import type { Tier } from '@/stores/tier-list-store'

type DeleteTierDialogProps = {
  open: boolean
  /** The tier the dialog asks about. It stays while the dialog closes. */
  tier: Tier | null
  onConfirm: (tier: Tier) => void
  onClose: () => void
  /** Places keyboard focus once the dialog has closed. */
  onClosed: (tier: Tier) => void
}

/** Asks before deleting a tier that holds players, and says what happens to them. */
export function DeleteTierDialog({
  open,
  tier,
  onConfirm,
  onClose,
  onClosed,
}: DeleteTierDialogProps) {
  const onePlayer = tier?.players.length === 1

  return (
    <AlertDialog open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <AlertDialogContent
        onCloseAutoFocus={(event) => {
          event.preventDefault()
          if (tier) {
            onClosed(tier)
          }
        }}
      >
        <AlertDialogHeader>
          <AlertDialogTitle>
            Delete tier {tier?.label} and its{' '}
            {onePlayer ? 'player' : `${tier?.players.length} players`}?
          </AlertDialogTitle>
          <AlertDialogDescription>
            {onePlayer ? 'He leaves' : 'They leave'} this Tier List. You can add{' '}
            {onePlayer ? 'him' : 'them'} again from the list.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Keep the tier</AlertDialogCancel>
          <AlertDialogAction variant="destructive" onClick={() => tier && onConfirm(tier)}>
            <Trash2 aria-hidden />
            Delete the tier
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
