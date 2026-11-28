import { Metric, Tile } from '@/components/bento'

import { formatDateTime } from './format'
import { useTimeLeft } from './use-time-left'

export function DeadlineTile({ gameweek, deadline }: { gameweek: number; deadline: string }) {
  const timeLeft = useTimeLeft(deadline)

  return (
    <Tile className="flex flex-col justify-center gap-6 lg:col-span-5">
      <h2 className="text-xl font-semibold">Gameweek {gameweek} deadline</h2>
      {timeLeft ? (
        <div className="grid grid-cols-3 gap-4">
          <Metric value={timeLeft.days} label="days" />
          <Metric value={timeLeft.hours} label="hours" />
          <Metric value={timeLeft.minutes} label="minutes" />
        </div>
      ) : (
        <p className="text-base">The deadline has passed.</p>
      )}
      <p className="border-t pt-4 text-base">
        <time dateTime={deadline}>{formatDateTime(deadline)}</time>
      </p>
    </Tile>
  )
}
