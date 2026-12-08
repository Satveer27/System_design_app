import { CircleAlert, Download } from 'lucide-react'
import { type ReactNode, useRef } from 'react'

import type { Plan } from '@/api/plans'
import { Tile } from '@/components/bento'
import { TextLink } from '@/components/form'
import { PINNED_FIRST_COLUMN, SEPARATE_BORDERS } from '@/components/pinned-column'
import { Button } from '@/components/ui/button'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useSignedInUser } from '@/features/auth/require-sign-in'
import { formatMoney, formatPointsLost } from '@/lib/format'
import { cn, FOCUS_RING } from '@/lib/utils'

import { squadImportFailure } from './plan-messages'
import { RulesVerdict } from './plan-verdict'
import type { SquadImport } from './use-plans'

const MIN_COMPARED = 2

/** Shown in place of a figure that needs the user's imported FPL squad. */
const NO_SQUAD = (
  <span className="inline-block max-w-20 font-sans whitespace-normal text-muted-foreground">
    No imported squad
  </span>
)

/** The number of transfers, with the free ones on a second line. */
function transfersMade({ transfers }: Plan): ReactNode {
  if (!transfers) return NO_SQUAD
  return (
    <>
      {transfers.count}
      <span className="block font-sans text-xs text-muted-foreground">{transfers.free} free</span>
    </>
  )
}

function transferCost({ transfers }: Plan): ReactNode {
  return transfers ? formatPointsLost(transfers.cost_points) : NO_SQUAD
}

type Figure = { label: string; value: (plan: Plan) => ReactNode; fpl?: boolean }

/** The figures compared, one table row each. `fpl` marks FPL's own expected points. */
const FIGURES: Figure[] = [
  {
    label: 'FPL expected',
    value: (plan) => `${plan.fpl_expected_points_total.toFixed(1)} pts`,
    fpl: true,
  },
  { label: 'Transfers', value: transfersMade },
  { label: 'Transfer cost', value: transferCost },
  { label: 'Budget left', value: (plan) => formatMoney(plan.validation.budget_remaining) },
  {
    label: 'Squad rules',
    value: (plan) => (
      <span className="font-sans">
        <RulesVerdict plan={plan} />
      </span>
    ),
  },
]

type ImportSquadNoteProps = { isImporting: boolean; error: Error | null; onImport: () => void }

/** Says what transfers are counted against, with the way to import the user's FPL squad. */
function ImportSquadNote({ isImporting, error, onImport }: ImportSquadNoteProps) {
  const hasLinkedTeam = useSignedInUser().fpl_team_id !== null

  if (!hasLinkedTeam) {
    return (
      <p className="text-[13px] text-muted-foreground">
        Transfers and their cost are counted against your FPL squad. To import it, link your FPL
        team ID in <TextLink to="/account">your account</TextLink>.
      </p>
    )
  }
  return (
    <div className="flex flex-col items-start gap-3">
      <p className="text-[13px] text-muted-foreground">
        Transfers and their cost are counted against your FPL squad, which is not imported for
        this gameweek yet.
      </p>
      <Button variant="secondary" size="sm" disabled={isImporting} onClick={onImport}>
        <Download aria-hidden />
        {isImporting ? 'Importing' : 'Import your FPL squad'}
      </Button>
      {error && (
        <p role="alert" className="flex items-start gap-2 text-[13px]">
          <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-bad" />
          {squadImportFailure(error)}
        </p>
      )}
    </div>
  )
}

function ComparisonTable({ plans }: { plans: Plan[] }) {
  return (
    <Table className={SEPARATE_BORDERS}>
      <TableCaption className="sr-only">Comparison of the ticked Plans</TableCaption>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead className={PINNED_FIRST_COLUMN}>
            <span className="sr-only">Figure</span>
          </TableHead>
          {plans.map((plan) => (
            <th
              key={plan.id}
              scope="col"
              className="max-w-40 min-w-20 p-2 text-right align-bottom text-[13px] font-medium wrap-anywhere"
            >
              {plan.name}
            </th>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {FIGURES.map(({ label, value, fpl }) => (
          <TableRow key={label} className="hover:bg-transparent">
            <th
              scope="row"
              className={cn(
                PINNED_FIRST_COLUMN,
                'py-2 pr-4 pl-2 text-left text-[13px] font-normal whitespace-nowrap text-muted-foreground in-[tr:last-child]:border-b-0!',
                fpl && 'text-fpl',
              )}
            >
              {label}
            </th>
            {plans.map((plan) => (
              <TableCell
                key={plan.id}
                className={cn('text-right font-mono text-[13px] tabular-nums', fpl && 'text-fpl')}
              >
                {value(plan)}
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

type PlanComparisonProps = {
  /** The Plans ticked in the list. */
  plans: Plan[]
  /** The page's one squad import. */
  importSquad: SquadImport
}

/**
 * The ticked Plans side by side, one column each. With fewer than two it says to tick more. After
 * a squad import asked for here, keyboard focus goes to the heading; a failed one shows here.
 */
export function PlanComparison({ plans, importSquad }: PlanComparisonProps) {
  const headingRef = useRef<HTMLHeadingElement>(null)
  const hasImportedSquad = plans.every((plan) => plan.transfers !== null)
  const askedForImport = importSquad.variables === 'comparison'

  function importThenFocusHeading() {
    importSquad.mutate('comparison', { onSuccess: () => headingRef.current?.focus() })
  }

  return (
    <Tile aria-labelledby="comparison-heading" className="flex flex-col gap-4 p-4 sm:p-6">
      <h2
        id="comparison-heading"
        ref={headingRef}
        tabIndex={-1}
        className={cn('rounded-sm text-xl font-semibold tracking-[-0.03em]', FOCUS_RING)}
      >
        Compare
      </h2>
      {plans.length < MIN_COMPARED ? (
        <p className="text-muted-foreground">Tick two or more Plans to compare them.</p>
      ) : (
        <>
          <ComparisonTable plans={plans} />
          <p className="text-xs text-muted-foreground">
            FPL expected is FPL&rsquo;s expected points for the starters, with the captain counted
            twice. Transfer cost is the points FPL takes for transfers beyond the free ones.
          </p>
          {!hasImportedSquad && (
            <ImportSquadNote
              isImporting={importSquad.isPending}
              error={askedForImport ? importSquad.error : null}
              onImport={importThenFocusHeading}
            />
          )}
        </>
      )}
    </Tile>
  )
}
