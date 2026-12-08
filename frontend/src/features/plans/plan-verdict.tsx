import { Check, CircleAlert, RefreshCw } from 'lucide-react'

import { failureReason } from '@/api/client'
import type { Plan } from '@/api/plans'
import { Tile } from '@/components/bento'
import { RuleCheck } from '@/components/rule-check'
import { StatCell } from '@/components/stat-cell'
import { StatusIndicator } from '@/components/status-indicator'
import { Button } from '@/components/ui/button'
import { formatMoney, plural } from '@/lib/format'

import { SQUAD_SIZE } from './placement'
import { ruleResults } from './plan-rules'
import type { SaveState } from './use-plan-editor'

type PlanFiguresProps = {
  /** The Plan as last saved. */
  plan: Plan
  squadSize: number
}

/**
 * The budget left, FPL's expected points total and the number of players picked. Under 900px the
 * row stays below the top bar while the page scrolls.
 */
export function PlanFigures({ plan, squadSize }: PlanFiguresProps) {
  return (
    <div className="grid grid-cols-3 gap-2 bg-background max-[900px]:sticky max-[900px]:top-14 max-[900px]:z-30 max-[900px]:py-2">
      <StatCell label="Budget left" value={formatMoney(plan.validation.budget_remaining)} />
      <StatCell label="FPL expected" value={plan.fpl_expected_points_total.toFixed(1)} fpl />
      <StatCell label="Players" value={`${squadSize} of ${SQUAD_SIZE}`} />
    </div>
  )
}

/** FPL's squad rules, each with a tick or the API's problems in words. */
export function PlanRules({ plan }: { plan: Plan }) {
  return (
    <Tile aria-labelledby="rules-heading" className="p-4">
      <h2 id="rules-heading" className="text-sm font-medium text-muted-foreground">
        Squad rules
      </h2>
      <ul className="mt-1 divide-y divide-divider">
        {ruleResults(plan.validation.problems).map((result) => (
          <RuleCheck key={result.rule} rule={result.rule} problems={result.problems} />
        ))}
      </ul>
    </Tile>
  )
}

/** Whether the Plan passes FPL's squad rules: a tick and "OK", or a cross and the number of problems. */
export function RulesVerdict({ plan }: { plan: Plan }) {
  const { valid, problems } = plan.validation

  return (
    <StatusIndicator
      status={valid ? 'ok' : 'bad'}
      label={valid ? 'OK' : plural(problems.length, 'problem')}
    />
  )
}

type SaveStatusProps = { state: SaveState; error: Error | null; onRetry: () => void }

/** Whether every edit is saved, an edit is waiting or being saved, or the last save failed, with a retry. */
export function SaveStatus({ state, error, onRetry }: SaveStatusProps) {
  if (state === 'failed') {
    return (
      <div role="alert" className="flex flex-wrap items-center gap-x-3 gap-y-2 text-xs">
        <p className="flex items-center gap-1.5">
          <CircleAlert aria-hidden className="size-3.5 shrink-0 text-bad" />
          Not saved. {failureReason(error)} The figures and rules are for the last saved Plan.
        </p>
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      </div>
    )
  }
  const Icon = state === 'saving' ? RefreshCw : Check

  return (
    <p role="status" className="flex items-center gap-1.5 text-xs text-muted-foreground">
      <Icon aria-hidden className="size-3.5" />
      {state === 'saving' ? 'Saving' : 'Saved'}
    </p>
  )
}
