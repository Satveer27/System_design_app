import { useId } from 'react'

import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import type { SquadMember } from '@/stores/plan-store'

import {
  type Formation,
  formationName,
  formationOf,
  FORMATIONS,
  formationSwaps,
} from './formation'

type FormationPickerProps = {
  squad: SquadMember[]
  onChange: (formation: Formation) => void
}

/**
 * The formation the starters make, and a list of the allowed formations to change to. A formation
 * the squad cannot make by swapping starters and bench players cannot be picked, and says so.
 */
export function FormationPicker({ squad, onChange }: FormationPickerProps) {
  const id = useId()
  const current = formationName(formationOf(squad))

  function change(name: string) {
    const formation = FORMATIONS.find((option) => formationName(option) === name)
    if (formation) {
      onChange(formation)
    }
  }

  return (
    <div className="flex items-center gap-3">
      <Label htmlFor={id} className="text-xs text-muted-foreground">
        Formation
      </Label>
      <Select value={current} onValueChange={change}>
        <SelectTrigger id={id} size="sm" className="font-mono tabular-nums">
          <SelectValue>{current}</SelectValue>
        </SelectTrigger>
        <SelectContent position="popper" align="start">
          {FORMATIONS.map((formation) => {
            const name = formationName(formation)
            const unavailable = formationSwaps(squad, formation) === null
            return (
              <SelectItem key={name} value={name} disabled={unavailable} className="font-mono">
                {name}
                {unavailable && <span className="font-sans text-xs">Not enough players</span>}
              </SelectItem>
            )
          })}
        </SelectContent>
      </Select>
    </div>
  )
}
