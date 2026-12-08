import { CircleAlert, Download, Plus } from 'lucide-react'
import { useId } from 'react'

import type { Plan } from '@/api/plans'
import { TextLink } from '@/components/form'
import { Button } from '@/components/ui/button'
import { useSignedInUser } from '@/features/auth/require-sign-in'

import { planLimitMessage, planStartFailure, squadImportFailure } from './plan-messages'
import { MAX_PLANS_PER_GAMEWEEK, type SquadImport, useCreatePlan } from './use-plans'

/** "Plan N" with the lowest N that no Plan in the list is named. */
function nextPlanName(plans: Plan[]): string {
  const taken = new Set(plans.map((plan) => plan.name))
  let number = 1
  while (taken.has(`Plan ${number}`)) {
    number += 1
  }
  return `Plan ${number}`
}

type StartPlanProps = {
  gameweek: number
  plans: Plan[]
  /** The page's one squad import. */
  importSquad: SquadImport
}

/**
 * Starts a Plan for the gameweek, blank or from the user's FPL squad, and opens it. At the limit
 * both buttons are disabled and the limit is explained. Without a linked FPL team ID the second
 * button is replaced by how to link one. A failed import shows here when the second button asked
 * for it.
 */
export function StartPlan({ gameweek, plans, importSquad }: StartPlanProps) {
  const limitId = useId()
  const hasLinkedTeam = useSignedInUser().fpl_team_id !== null
  const create = useCreatePlan(gameweek)
  const askedForImport = importSquad.variables === 'start'
  const atLimit = plans.length >= MAX_PLANS_PER_GAMEWEEK
  const cannotStart = atLimit || create.isPending || importSquad.isPending
  const name = nextPlanName(plans)
  const isImporting =
    (askedForImport && importSquad.isPending) ||
    (create.isPending && create.variables.start_from === 'imported_squad')
  const failure =
    askedForImport && importSquad.error
      ? squadImportFailure(importSquad.error)
      : create.error && planStartFailure(create.error, gameweek)

  function startBlank() {
    importSquad.reset()
    create.mutate({ name, start_from: 'blank' })
  }

  function startFromSquad() {
    create.reset()
    importSquad.mutate('start', {
      onSuccess: () => create.mutate({ name, start_from: 'imported_squad' }),
    })
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        <Button
          variant="secondary"
          disabled={cannotStart}
          aria-describedby={limitId}
          onClick={startBlank}
        >
          <Plus aria-hidden />
          {create.isPending && !isImporting ? 'Starting' : 'New Plan'}
        </Button>
        {hasLinkedTeam && (
          <Button
            variant="secondary"
            disabled={cannotStart}
            aria-describedby={limitId}
            onClick={startFromSquad}
          >
            <Download aria-hidden />
            {isImporting ? 'Importing' : 'Start from your FPL squad'}
          </Button>
        )}
      </div>
      <p id={limitId} className="text-[13px] text-muted-foreground empty:hidden">
        {atLimit && planLimitMessage(gameweek)}
      </p>
      {!hasLinkedTeam && (
        <p className="text-[13px] text-muted-foreground">
          To start from your FPL squad, link your FPL team ID in{' '}
          <TextLink to="/account">your account</TextLink>.
        </p>
      )}
      {failure && (
        <p role="alert" className="flex items-start gap-2 text-[13px]">
          <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-bad" />
          {failure}
        </p>
      )}
    </div>
  )
}
