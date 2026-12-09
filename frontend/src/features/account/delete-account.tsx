import { CircleAlert, Trash2 } from 'lucide-react'
import { useState } from 'react'

import { failureReason } from '@/api/client'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'

import { useDeleteAccount } from './use-account'

const DELETED_WITH_THE_ACCOUNT = [
  'Your email address, username and password',
  'Your linked FPL team ID and the squads imported with it',
  'Your Plans',
  'Your Tier Lists. Links you shared to them stop working',
  'Your Favourites',
  'Your sessions. You are signed out on every device',
]

type ConfirmDeletionProps = {
  error: Error | null
  isPending: boolean
  onConfirm: () => void
}

function ConfirmDeletion({ error, isPending, onConfirm }: ConfirmDeletionProps) {
  return (
    <>
      <AlertDialogHeader>
        <AlertDialogTitle>Delete your account?</AlertDialogTitle>
        <AlertDialogDescription>
          This cannot be undone. All of this is deleted at once:
        </AlertDialogDescription>
      </AlertDialogHeader>
      <ul className="flex list-disc flex-col gap-2 pl-5 marker:text-faint">
        {DELETED_WITH_THE_ACCOUNT.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      {error && (
        <p role="alert" className="flex items-start gap-2">
          <CircleAlert aria-hidden className="h-5 w-4 shrink-0 text-bad" />
          Your account could not be deleted. {failureReason(error)} Try again.
        </p>
      )}
      <AlertDialogFooter>
        <AlertDialogCancel size="lg" disabled={isPending}>
          Keep my account
        </AlertDialogCancel>
        <AlertDialogAction
          variant="destructive"
          size="lg"
          aria-disabled={isPending}
          className="aria-disabled:opacity-50"
          onClick={(event) => {
            event.preventDefault()
            if (!isPending) onConfirm()
          }}
        >
          <Trash2 aria-hidden />
          {isPending ? 'Deleting' : 'Delete my account'}
        </AlertDialogAction>
      </AlertDialogFooter>
    </>
  )
}

/** Shown once the account is gone. Its link loads the home page as a new page load. */
function DeletedNotice() {
  return (
    <>
      <AlertDialogHeader>
        <AlertDialogTitle>Your account is deleted.</AlertDialogTitle>
        <AlertDialogDescription>
          Everything saved with it is gone, and you are signed out on every device.
        </AlertDialogDescription>
      </AlertDialogHeader>
      <AlertDialogFooter>
        <Button asChild>
          <a href="/" ref={(link) => link?.focus()}>
            Go to the home page
          </a>
        </Button>
      </AlertDialogFooter>
    </>
  )
}

/** The button that opens the confirmation, and the dialog that lists what is deleted. */
export function DeleteAccount() {
  const [isOpen, setIsOpen] = useState(false)
  const { mutate, reset, error, isPending, isSuccess } = useDeleteAccount()

  function handleOpenChange(nextOpen: boolean) {
    if (isPending || isSuccess) return
    setIsOpen(nextOpen)
    reset()
  }

  return (
    <AlertDialog open={isOpen} onOpenChange={handleOpenChange}>
      <AlertDialogTrigger asChild>
        <Button variant="secondary" size="lg">
          <Trash2 aria-hidden />
          Delete account
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        {isSuccess ? (
          <DeletedNotice />
        ) : (
          <ConfirmDeletion error={error} isPending={isPending} onConfirm={() => mutate()} />
        )}
      </AlertDialogContent>
    </AlertDialog>
  )
}
