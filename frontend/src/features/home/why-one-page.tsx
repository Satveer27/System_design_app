import { cn } from '@/lib/utils'

import { useScrollProgress } from './use-scroll-progress'

const PROBLEM =
  'Team news on one site. Prices on another. Fixtures in a spreadsheet from three seasons ago.'
const ANSWER = 'Now it all lives on one page.'

const problemWords = PROBLEM.split(' ')
const words = [...problemWords, ...ANSWER.split(' ')]

/** A statement whose words light up one by one as the page scrolls. */
export function WhyOnePage() {
  const ref = useScrollProgress<HTMLElement>(1.7)

  return (
    <section ref={ref} aria-label="Why one page" className="py-[170px]">
      <p className="mx-auto max-w-[980px] px-[clamp(20px,4vw,40px)] text-[clamp(32px,4.2vw,56px)] leading-[1.14] font-semibold tracking-[-0.04em] text-pretty">
        {words.map((word, index) => (
          <span key={index}>
            <span
              className={cn(
                'transition-opacity duration-200 ease-linear',
                index < problemWords.length && 'text-muted-foreground',
              )}
              style={{
                opacity: `clamp(.14, calc(var(--p, 1) * ${1.35 * words.length} - ${index}), 1)`,
              }}
            >
              {word}
            </span>{' '}
          </span>
        ))}
      </p>
    </section>
  )
}
