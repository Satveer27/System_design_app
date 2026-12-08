import { X } from 'lucide-react'
import { useId } from 'react'

import type { Position } from '@/api/players'
import { Field } from '@/components/form'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { POSITIONS } from '@/lib/positions'
import { useDebouncedText } from '@/lib/use-debounced-text'

import {
  CLEARED_FILTERS,
  hasActiveFilter,
  NAME_MAX_LENGTH,
  parseMaxPrice,
  type PlayerFilters,
} from './player-filters'
import { useClubOptions } from './use-club-options'
import type { UpdatePlayerFilters } from './use-player-filters'

const ALL = 'all'

type PositionChipsProps = {
  position: Position | null
  onChange: (position: Position | null) => void
}

function PositionChips({ position, onChange }: PositionChipsProps) {
  return (
    <ToggleGroup
      type="single"
      variant="outline"
      size="sm"
      spacing={2}
      aria-label="Position"
      value={position ?? ALL}
      onValueChange={(value) => {
        if (value !== '') {
          onChange(POSITIONS.find((item) => item.code === value)?.code ?? null)
        }
      }}
    >
      <ToggleGroupItem value={ALL}>All</ToggleGroupItem>
      {POSITIONS.map((item) => (
        <ToggleGroupItem key={item.code} value={item.code}>
          {item.code}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

type ClubSelectProps = { clubId: number | null; onChange: (clubId: number | null) => void }

/** The club filter. A club ID from the URL that is not in the list is shown by its number. */
function ClubSelect({ clubId, onChange }: ClubSelectProps) {
  const id = useId()
  const clubs = useClubOptions()
  const isListed = clubs.some((club) => club.id === clubId)

  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={id} className="text-xs text-muted-foreground">
        Club
      </Label>
      <Select
        value={clubId === null ? ALL : String(clubId)}
        onValueChange={(value) => onChange(value === ALL ? null : Number(value))}
      >
        <SelectTrigger id={id} className="w-full">
          <SelectValue />
        </SelectTrigger>
        <SelectContent position="popper" className="max-h-80">
          <SelectItem value={ALL}>All clubs</SelectItem>
          {clubId !== null && !isListed && (
            <SelectItem value={String(clubId)}>Club {clubId}</SelectItem>
          )}
          {clubs.map((club) => (
            <SelectItem key={club.id} value={String(club.id)}>
              {club.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  )
}

type PlayerFilterBarProps = { filters: PlayerFilters; update: UpdatePlayerFilters }

/**
 * Name, maximum price, club and position filters, each written to the URL as it changes.
 * The two text fields are written once typing pauses.
 */
export function PlayerFilterBar({ filters, update }: PlayerFilterBarProps) {
  const [name, setName] = useDebouncedText(filters.name, (text) =>
    update({ name: text }, { replace: true }),
  )
  const [maxPrice, setMaxPrice] = useDebouncedText(filters.maxPrice, (text) =>
    update({ maxPrice: text }, { replace: true }),
  )
  const priceIsInvalid = maxPrice !== '' && parseMaxPrice(maxPrice) === undefined

  function clear() {
    setName('')
    setMaxPrice('')
    update(CLEARED_FILTERS)
  }

  return (
    <div className="@container flex flex-col gap-4">
      <div className="grid grid-cols-2 items-start gap-x-3 gap-y-4 @min-[820px]:grid-cols-[minmax(0,1fr)_11rem_14rem]">
        <div className="col-span-2 @min-[820px]:col-span-1">
          <Field
            label="Name"
            type="search"
            placeholder="Search players"
            autoComplete="off"
            maxLength={NAME_MAX_LENGTH}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <Field
          label="Maximum price, £m"
          inputMode="decimal"
          placeholder="Any"
          autoComplete="off"
          value={maxPrice}
          error={priceIsInvalid ? 'Enter a price from 0 to 999.9.' : undefined}
          onChange={(event) => setMaxPrice(event.target.value)}
        />
        <ClubSelect clubId={filters.clubId} onChange={(clubId) => update({ clubId })} />
      </div>
      <div className="flex min-h-8 flex-wrap items-center justify-between gap-3">
        <PositionChips position={filters.position} onChange={(position) => update({ position })} />
        {hasActiveFilter(filters) && (
          <Button variant="ghost" size="sm" onClick={clear}>
            <X aria-hidden />
            Clear filters
          </Button>
        )}
      </div>
    </div>
  )
}
