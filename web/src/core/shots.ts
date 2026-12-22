import type { Fix, ShotSummary, ShotType } from './types'
import { rangeStatus } from './measures'

export const SHOT_NAMES: Record<ShotType, string> = {
  serve: 'Serve',
  forehand: 'Forehand',
  backhand: 'Backhand',
  forehand_lob: 'Forehand lob',
  backhand_lob: 'Backhand lob',
  chiquita: 'Chiquita',
  forehand_off_glass: 'Forehand off the glass',
  backhand_off_glass: 'Backhand off the glass',
  bajada: 'Bajada',
  contrapared: 'Contrapared',
  forehand_volley: 'Forehand volley',
  backhand_volley: 'Backhand volley',
  drop_shot: 'Drop shot',
  bandeja: 'Bandeja',
  vibora: 'Víbora',
  smash: 'Smash',
}

export const SHOT_GROUPS: { name: string; types: ShotType[] }[] = [
  { name: 'Overheads', types: ['bandeja', 'vibora', 'smash'] },
  { name: 'At the net', types: ['forehand_volley', 'backhand_volley', 'drop_shot'] },
  {
    name: 'From the back',
    types: ['forehand', 'backhand', 'forehand_lob', 'backhand_lob', 'chiquita', 'serve'],
  },
  {
    name: 'Off the glass',
    types: ['forehand_off_glass', 'backhand_off_glass', 'bajada', 'contrapared'],
  },
]

/** The shot types that occur, most frequent first. */
export function shotTypesIn(shots: ShotSummary[]): { type: ShotType; count: number }[] {
  const counts = new Map<ShotType, number>()
  for (const shot of shots) counts.set(shot.type, (counts.get(shot.type) ?? 0) + 1)
  return [...counts]
    .map(([type, count]) => ({ type, count }))
    .sort((a, b) => b.count - a.count || SHOT_NAMES[a.type].localeCompare(SHOT_NAMES[b.type]))
}

/** How many of the clearly seen measurements are in the good range. */
export function countInRange(shots: ShotSummary[]): { good: number; all: number } {
  const statuses = shots.flatMap((shot) => shot.measurements.map(rangeStatus))
  const good = statuses.filter((status) => status === 'good').length
  return { good, all: good + statuses.filter((status) => status === 'off').length }
}

/** Share of the clearly seen measurements that are in the good range, or null if there are none. */
export function shareInRange(shots: ShotSummary[]): number | null {
  const { good, all } = countInRange(shots)
  return all ? good / all : null
}

/** The shot of this type with the most measurements in the good range. */
export function bestShot(shots: ShotSummary[], type: ShotType): ShotSummary | undefined {
  return shots
    .filter((shot) => shot.type === type)
    .reduce<ShotSummary | undefined>((best, shot) => {
      if (!best) return shot
      return (shareInRange([shot]) ?? -1) > (shareInRange([best]) ?? -1) ? shot : best
    }, undefined)
}

/** The shot that shows a fix most clearly: the one furthest outside the range. */
export function clearestExample(fix: Fix, shots: ShotSummary[]): number {
  let worst = fix.shot_numbers[0]
  let worstMiss = -1
  for (const shot of shots) {
    if (!fix.shot_numbers.includes(shot.number)) continue
    const m = shot.measurements.find((measurement) => measurement.key === fix.measure)
    if (!m) continue
    const miss = Math.max((m.low ?? m.value) - m.value, m.value - (m.high ?? m.value))
    if (miss > worstMiss) {
      worst = shot.number
      worstMiss = miss
    }
  }
  return worst
}
