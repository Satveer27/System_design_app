const SATURDAY = 6
const DEADLINE_HOUR = 11

/** The sample deadline: the first Saturday at 11:00 after `now`. */
function nextSampleDeadline(now: number) {
  const deadline = new Date(now)
  deadline.setHours(DEADLINE_HOUR, 0, 0, 0)
  deadline.setDate(deadline.getDate() + ((SATURDAY - deadline.getDay() + 7) % 7))
  if (deadline.getTime() <= now) deadline.setDate(deadline.getDate() + 7)
  return deadline.getTime()
}

/** Time left to the sample deadline, as "5d 12h 04m". */
export function timeToDeadline(now: number) {
  const minutes = Math.floor((nextSampleDeadline(now) - now) / 60_000)
  const pad = (value: number) => String(value).padStart(2, '0')
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor(minutes / 60) % 24
  return `${days}d ${pad(hours)}h ${pad(minutes % 60)}m`
}
