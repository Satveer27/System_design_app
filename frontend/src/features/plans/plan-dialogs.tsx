import { CircleAlert, Trash2 } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import { failureMessage } from '@/api/client'
import type { Plan } from '@/api/plans'
import { Field } from '@/components/form'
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
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { plural } from '@/lib/format'
import { MAX_NAME_LENGTH } from '@/lib/limits'

import { useDeletePlan, useRenamePlan } from './use-plans'

type PlanDialogProps = {
  plan: Plan
  onClose: () => void
  /** Runs when the dialog has closed and keyboard focus has to go somewhere. */
  onCloseAutoFocus: (event: Event) => void
}

/** An open dialog that renames the Plan and closes once the new name is saved. */
export function RenamePlanDialog({ plan, onClose, onCloseAutoFocus }: PlanDialogProps) {
  const rename = useRenamePlan(plan)
  const [name, setName] = useState(plan.name)
  const [isMissing, setIsMissing] = useState(false)
  const saveError = rename.error && `The Plan was not renamed. ${failureMessage(rename.error)}`

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const typed = name.trim()
    setIsMissing(typed === '')
    if (typed === plan.name) {
      onClose()
    } else if (typed !== '' && !rename.isPending) {
      rename.mutate(typed, { onSuccess: onClose })
    }
  }

  return (
    <Dialog open onOpenChange={() => !rename.isPending && onClose()}>
      <DialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-6">
          <DialogHeader>
            <DialogTitle>Rename this Plan</DialogTitle>
            <DialogDescription>Up to {MAX_NAME_LENGTH} characters.</DialogDescription>
          </DialogHeader>
          <Field
            label="Name"
            value={name}
            maxLength={MAX_NAME_LENGTH}
            autoComplete="off"
            error={isMissing ? 'Enter a name.' : (saveError ?? undefined)}
            onChange={(event) => setName(event.target.value)}
          />
          <DialogFooter>
            <Button
              type="button"
              variant="secondary"
              size="lg"
              disabled={rename.isPending}
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button type="submit" size="lg" disabled={rename.isPending}>
              {rename.isPending ? 'Saving' : 'Save name'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

/** An open dialog that asks before deleting the Plan and closes once it is deleted. */
export function DeletePlanDialog({ plan, onClose, onCloseAutoFocus }: PlanDialogProps) {
  const remove = useDeletePlan(plan)

  return (
    <AlertDialog open onOpenChange={() => !remove.isPending && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle className="wrap-anywhere">Delete {plan.name}?</AlertDialogTitle>
          <AlertDialogDescription>
            This cannot be undone. The Plan and its {plural(plan.players.length, 'player')} are
            deleted.
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.error && (
          <p role="alert" className="flex items-start gap-2">
            <CircleAlert aria-hidden className="h-5 w-4 shrink-0 text-bad" />
            The Plan was not deleted. {failureMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel size="lg" disabled={remove.isPending}>
            Keep it
          </AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            size="lg"
            aria-disabled={remove.isPending}
            className="aria-disabled:opacity-50"
            onClick={(event) => {
              event.preventDefault()
              if (!remove.isPending) remove.mutate(undefined, { onSuccess: onClose })
            }}
          >
            <Trash2 aria-hidden />
            {remove.isPending ? 'Deleting' : 'Delete Plan'}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
