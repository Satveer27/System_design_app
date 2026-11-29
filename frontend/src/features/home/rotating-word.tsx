import { cn } from '@/lib/utils'

const WORDS = ['explained.', 'compared.', 'planned.', 'predicted.']
const WORD_DURATION = 3000

/** The headline's last word, which rotates. With reduced motion it stays on the first one. */
export function RotatingWord({ now }: { now: number }) {
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const current = still ? 0 : Math.floor(now / WORD_DURATION) % WORDS.length
  const previous = (current + WORDS.length - 1) % WORDS.length

  return (
    <span className="inline-grid align-top text-dim">
      {WORDS.map((word, index) => (
        <span
          key={word}
          aria-hidden={index !== current}
          className={cn(
            '[grid-area:1/1] transition-[opacity,translate,filter] duration-700 ease-[cubic-bezier(.2,.7,.1,1)]',
            index !== current && 'opacity-0 blur-[10px]',
            index !== current && (index === previous ? '-translate-y-[45%]' : 'translate-y-[45%]'),
          )}
        >
          {word}
        </span>
      ))}
    </span>
  )
}
