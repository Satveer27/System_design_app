import { drawField } from './draw-field'
import { RotatingWord } from './rotating-word'
import { timeToDeadline } from './sample-deadline'
import { useDotCanvas } from './use-dot-canvas'
import { useNow } from './use-now'

export function HeroSection() {
  const field = useDotCanvas(drawField)
  const now = useNow()

  return (
    <section className="relative overflow-clip pt-24 pb-[72px]">
      <canvas
        ref={field}
        aria-hidden
        className="pointer-events-none absolute inset-0 size-full text-foreground"
      />
      <div className="relative mx-auto flex max-w-[1000px] flex-col items-center gap-[26px] px-[clamp(20px,4vw,40px)] text-center">
        <p className="flex animate-blur-in items-center gap-2.5 text-[15px] font-medium text-muted-foreground [animation-delay:50ms]">
          <span aria-hidden className="size-[7px] rounded-full bg-foreground motion-safe:animate-live" />
          <span>
            Next deadline in <span className="font-mono tabular-nums">{timeToDeadline(now)}</span>
          </span>
        </p>
        <h1 className="animate-blur-in text-[clamp(46px,6.4vw,92px)] leading-[1.02] font-semibold tracking-[-0.055em] [animation-delay:150ms]">
          Every player,
          <br />
          <RotatingWord now={now} />
        </h1>
        <p className="max-w-[620px] animate-blur-in text-[clamp(18px,1.6vw,21px)] text-balance text-muted-foreground [animation-delay:250ms]">
          Form, fixtures, prices and predictions for every Fantasy Premier League player, with a
          pitch that checks the rules while you plan.
        </p>
        <a
          href="#start"
          className="mt-1 inline-flex h-12 animate-blur-in items-center rounded-full bg-primary px-6 text-base font-medium text-primary-foreground transition-opacity [animation-delay:350ms] hover:opacity-85"
        >
          Load my squad
        </a>
      </div>
    </section>
  )
}
