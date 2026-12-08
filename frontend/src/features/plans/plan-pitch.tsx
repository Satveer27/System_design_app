import { PitchToken, TOKEN_WIDTH } from '@/components/pitch-token'
import { POSITIONS } from '@/lib/positions'
import { cn } from '@/lib/utils'
import type { SquadMember } from '@/stores/plan-store'

import { BENCH_ORDERS } from './placement'

const STRIPES =
  'bg-[repeating-linear-gradient(180deg,transparent_0_63px,color-mix(in_srgb,var(--text)_2.5%,transparent)_63px_126px)]'
const LINE = 'absolute left-1/2 -translate-x-1/2 border border-foreground/16'
const ROW = 'relative flex min-h-[100px] items-start'
const PLACE = 'flex min-w-0 flex-1 justify-center'

/** The touchline, the penalty area at the goalkeeper's end and half of the centre circle. */
function PitchLines() {
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute inset-3 rounded-xl border border-foreground/16"
    >
      <div className={cn(LINE, 'top-0 h-20 w-48 border-t-0')} />
      <div className={cn(LINE, 'bottom-0 h-12 w-24 rounded-t-full border-b-0')} />
    </div>
  )
}

/** A dashed outline where a player can go, with what the place is for. */
function EmptyPlace({ label }: { label: string }) {
  return (
    <span className={cn('flex flex-col items-center gap-1', TOKEN_WIDTH)}>
      <span className="h-[55px] w-10 rounded-[6px] border border-dashed border-foreground/25" />
      <span className="text-[11px] leading-5 text-muted-foreground">{label}</span>
    </span>
  )
}

type PlanPitchProps = {
  squad: SquadMember[]
  selectedId: number | null
  /** The player who pops in, as the last one added. */
  arrivingId: number | null
  onSelect: (playerId: number) => void
}

/** The starting eleven in a row per position on the pitch, over the bench in its order. */
export function PlanPitch({ squad, selectedId, arrivingId, onSelect }: PlanPitchProps) {
  const starters = squad.filter((member) => member.place.slot === 'pitch')

  function token({ player }: SquadMember) {
    return (
      <PitchToken
        player={player}
        selected={player.id === selectedId}
        arriving={player.id === arrivingId}
        onSelect={() => onSelect(player.id)}
      />
    )
  }

  return (
    <div className="@container overflow-hidden rounded-3xl border">
      <section
        aria-label="Starting eleven"
        className={cn('relative flex flex-col gap-3 bg-pitch px-1 pt-7 pb-5', STRIPES)}
      >
        <PitchLines />
        {POSITIONS.map(({ code, name }) => {
          const row = starters.filter((member) => member.player.position === code)
          return (
            <ul key={code} aria-label={name} className={ROW}>
              {row.map((member) => (
                <li key={member.player.id} className={PLACE}>
                  {token(member)}
                </li>
              ))}
              {row.length === 0 && (
                <li className={PLACE}>
                  <EmptyPlace label={code} />
                </li>
              )}
            </ul>
          )
        })}
      </section>
      <section aria-labelledby="bench-heading" className="border-t bg-surface-2 px-1 pt-3 pb-4">
        <h3 id="bench-heading" className="mb-3 text-center text-xs font-medium text-muted-foreground">
          Bench
        </h3>
        <ol className={ROW}>
          {BENCH_ORDERS.map((order) => {
            const member = squad.find(({ place }) => place.bench_order === order)
            return (
              <li key={order} className={PLACE}>
                {member ? token(member) : <EmptyPlace label={`Bench ${order}`} />}
              </li>
            )
          })}
        </ol>
      </section>
    </div>
  )
}
