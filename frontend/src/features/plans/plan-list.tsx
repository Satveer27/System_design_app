import { Ellipsis, Pencil, Trash2 } from 'lucide-react'
import { type RefObject, useRef } from 'react'

import type { Plan } from '@/api/plans'
import { TextLink } from '@/components/form'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatDateTime } from '@/lib/format'

import { SQUAD_SIZE } from './placement'
import { RulesVerdict } from './plan-verdict'
import { planPath } from './use-plans'

/** The button of a row's menu, while the row is on the page. */
export type MenuButton = RefObject<HTMLButtonElement | null>

type PlanActions = {
  onCompare: (planId: number, isCompared: boolean) => void
  onRename: (plan: Plan, menuButton: MenuButton) => void
  onDelete: (plan: Plan, menuButton: MenuButton) => void
}

type PlanRowProps = PlanActions & { plan: Plan; isCompared: boolean }

function PlanRow({ plan, isCompared, onCompare, onRename, onDelete }: PlanRowProps) {
  const menuButton = useRef<HTMLButtonElement>(null)

  return (
    <TableRow>
      <TableCell>
        <Checkbox
          checked={isCompared}
          aria-label={`Compare ${plan.name}`}
          className="relative after:absolute after:-inset-3"
          onCheckedChange={(checked) => onCompare(plan.id, checked === true)}
        />
      </TableCell>
      <TableCell className="font-medium wrap-anywhere whitespace-normal">
        <TextLink to={planPath(plan.id)}>{plan.name}</TextLink>
      </TableCell>
      <TableCell className="text-right font-mono text-[13px] tabular-nums max-sm:hidden">
        {plan.players.length} of {SQUAD_SIZE}
      </TableCell>
      <TableCell>
        <RulesVerdict plan={plan} />
      </TableCell>
      <TableCell className="text-[13px] text-muted-foreground max-sm:hidden">
        <time dateTime={plan.updated_at}>{formatDateTime(plan.updated_at)}</time>
      </TableCell>
      <TableCell className="text-right">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              ref={menuButton}
              variant="ghost"
              size="icon-sm"
              aria-label={`Rename or delete ${plan.name}`}
            >
              <Ellipsis aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => onRename(plan, menuButton)}>
              <Pencil aria-hidden />
              Rename
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={() => onDelete(plan, menuButton)}>
              <Trash2 aria-hidden />
              Delete
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </TableCell>
    </TableRow>
  )
}

type PlanListProps = PlanActions & {
  plans: Plan[]
  /** The IDs of the Plans left out of the comparison. */
  uncomparedIds: number[]
}

/** The user's Plans, one row each: a tick to compare it, a link that opens it, and a menu to rename or delete it. */
export function PlanList({ plans, uncomparedIds, ...actions }: PlanListProps) {
  return (
    <Table>
      <TableCaption className="sr-only">Your Plans</TableCaption>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead className="w-0">Compare</TableHead>
          <TableHead>Plan</TableHead>
          <TableHead className="text-right max-sm:hidden">Players</TableHead>
          <TableHead>Rules</TableHead>
          <TableHead className="max-sm:hidden">Edited</TableHead>
          <TableHead className="w-0">
            <span className="sr-only">Rename or delete</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {plans.map((plan) => (
          <PlanRow
            key={plan.id}
            plan={plan}
            isCompared={!uncomparedIds.includes(plan.id)}
            {...actions}
          />
        ))}
      </TableBody>
    </Table>
  )
}
