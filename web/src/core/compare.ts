import type { History, Measurement } from './types'
import { rangeStatus } from './measures'

export type Change =
  'now_good' | 'still_good' | 'closer' | 'same' | 'further' | 'now_off' | 'not_sure' | 'no_target'

export const CHANGE_NAMES: Record<Change, string> = {
  now_good: 'Now in range',
  still_good: 'In range both times',
  closer: 'Closer to range',
  same: 'No real change',
  further: 'Further from range',
  now_off: 'Slipped out of range',
  not_sure: 'Not sure',
  no_target: 'No target',
}

/** The changes in the order worth reading them. */
export const CHANGE_GROUPS: { name: string; changes: Change[] }[] = [
  { name: 'Better', changes: ['now_good', 'closer'] },
  { name: 'Worse', changes: ['now_off', 'further'] },
  { name: 'About the same', changes: ['still_good', 'same'] },
  { name: 'Not judged', changes: ['not_sure', 'no_target'] },
]

/** How far a value is outside its good range. */
const miss = (m: Measurement) =>
  Math.max((m.low ?? m.value) - m.value, m.value - (m.high ?? m.value), 0)

export function compareMeasurements(then: Measurement, now: Measurement): Change {
  const statuses = [rangeStatus(then), rangeStatus(now)]
  if (statuses.includes('not_sure')) return 'not_sure'
  if (statuses.includes('no_target')) return 'no_target'
  const [before, after] = [miss(then), miss(now)]
  if (after === 0) return before === 0 ? 'still_good' : 'now_good'
  if (before === 0) return 'now_off'
  // Ignore changes too small to feel: under a twentieth of the good range
  const tolerance = now.low != null && now.high != null ? (now.high - now.low) / 20 : 0
  if (Math.abs(after - before) <= tolerance) return 'same'
  return after < before ? 'closer' : 'further'
}

/** Per session, the share of clearly seen measurements that were in the good range. */
export function shareBySession(history: History): Map<string, number> {
  const totals = new Map<string, { good: number; all: number }>()
  for (const { points } of history.measures) {
    for (const point of points) {
      if (point.in_range == null) continue
      const total = totals.get(point.session_id) ?? { good: 0, all: 0 }
      total.good += point.in_range
      total.all += point.shots
      totals.set(point.session_id, total)
    }
  }
  return new Map([...totals].map(([id, { good, all }]) => [id, good / all]))
}
