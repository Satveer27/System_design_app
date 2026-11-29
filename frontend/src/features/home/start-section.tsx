import { useState, type FormEvent } from 'react'

import { drawSphere } from './draw-sphere'
import { useDotCanvas } from './use-dot-canvas'
import { useScrollProgress } from './use-scroll-progress'

function teamMessage(teamId: string) {
  if (!/^\d{1,10}$/.test(teamId)) return 'Team IDs are numbers only, like 4120337.'
  return `Demo: team ${teamId} would load here.`
}

export function StartSection() {
  const sphere = useDotCanvas(drawSphere)
  const content = useScrollProgress<HTMLDivElement>(1)
  const [message, setMessage] = useState('')

  function loadSquad(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const teamId = String(new FormData(event.currentTarget).get('teamId')).trim()
    setMessage(teamMessage(teamId))
  }

  return (
    <section id="start" className="relative overflow-hidden bg-background-alt pt-[200px] pb-[190px]">
      <canvas ref={sphere} aria-hidden className="absolute inset-0 size-full text-foreground" />
      <div
        ref={content}
        className="relative mx-auto flex max-w-[900px] flex-col items-center gap-7 px-[clamp(20px,4vw,40px)] text-center"
        style={{
          transform: 'scale(calc(.88 + .12 * min(1, var(--p, 1) / .7)))',
          opacity: 'calc(.3 + .7 * min(1, var(--p, 1) / .7))',
        }}
      >
        <h2 className="text-[clamp(46px,6.4vw,96px)] leading-none font-semibold tracking-[-0.055em] text-balance">
          Your team ID. <span className="text-dim">That's it.</span>
        </h2>
        <p className="max-w-[520px] text-xl text-muted-foreground">
          Browse without an account. Sign in with Google or an email link when you want to save
          Plans and tier lists.
        </p>
        <form
          onSubmit={loadSquad}
          aria-describedby="team-help"
          className="flex w-full max-w-[480px] flex-wrap justify-center gap-2.5"
        >
          <label htmlFor="team-id" className="sr-only">
            Your FPL team ID
          </label>
          <input
            id="team-id"
            name="teamId"
            inputMode="numeric"
            autoComplete="off"
            placeholder="FPL team ID, e.g. 4120337"
            className="h-[52px] flex-[1_1_240px] rounded-full border bg-card px-[22px] text-base placeholder:text-muted-foreground"
          />
          <button
            type="submit"
            className="h-[52px] cursor-pointer rounded-full bg-primary px-[26px] text-base font-medium text-primary-foreground transition-opacity hover:opacity-85"
          >
            Load my squad
          </button>
        </form>
        <p id="team-help" className="-mt-2.5 text-sm text-muted-foreground">
          It's the number in the address of your Points page.
        </p>
        <p role="status" className="-mt-2.5 text-sm empty:hidden">
          {message}
        </p>
      </div>
    </section>
  )
}
