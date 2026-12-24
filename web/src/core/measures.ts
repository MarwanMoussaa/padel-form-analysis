import type { Measurement, MeasureKey } from './types'

interface MeasureInfo {
  name: string
  /** What the number means, for someone seeing it the first time. */
  help: string
  group: 'body' | 'ball'
  unit: string
  decimals: number
  /** The axis always covers at least this much, so small wobbles don't look like big changes. */
  minSpan: number
}

export const MEASURES: Record<MeasureKey, MeasureInfo> = {
  contact_height: {
    name: 'Contact height',
    help: 'How far above your hitting shoulder you meet the ball',
    group: 'body',
    unit: ' cm',
    decimals: 0,
    minSpan: 40,
  },
  elbow_angle: {
    name: 'Elbow angle',
    help: 'Your hitting arm at contact. 180° is a straight arm',
    group: 'body',
    unit: '°',
    decimals: 0,
    minSpan: 50,
  },
  knee_angle: {
    name: 'Knee angle',
    help: 'Your more bent knee at contact. 180° is a straight leg',
    group: 'body',
    unit: '°',
    decimals: 0,
    minSpan: 50,
  },
  shoulder_turn: {
    name: 'Shoulder turn',
    help: 'The most your shoulders turn away from the net before you hit. 90° is side-on',
    group: 'body',
    unit: '°',
    decimals: 0,
    minSpan: 50,
  },
  turn_moving_back: {
    name: 'Turn while moving back',
    help: 'How far your shoulders stay turned as you go back. 90° is side-on',
    group: 'body',
    unit: '°',
    decimals: 0,
    minSpan: 50,
  },
  hip_height: {
    name: 'Hip height',
    help: 'Your lowest point just before contact. 100% is standing up straight',
    group: 'body',
    unit: '%',
    decimals: 0,
    minSpan: 40,
  },
  backswing_height: {
    name: 'Backswing height',
    help: 'How far your racket hand gets above your shoulder on the way back',
    group: 'body',
    unit: ' cm',
    decimals: 0,
    minSpan: 40,
  },
  elbow_height: {
    name: 'Elbow height',
    help: 'How far your hitting elbow gets above your shoulder before you swing',
    group: 'body',
    unit: ' cm',
    decimals: 0,
    minSpan: 40,
  },
  free_hand_height: {
    name: 'Free hand height',
    help: 'How far your other hand gets above your shoulder before you swing',
    group: 'body',
    unit: ' cm',
    decimals: 0,
    minSpan: 40,
  },
  move_forward: {
    name: 'Move forward after',
    help: 'How far you move towards the net in the 1.5 seconds after you hit',
    group: 'body',
    unit: ' m',
    decimals: 2,
    minSpan: 1,
  },
  contact_in_front: {
    name: 'Contact in front',
    help: 'How far in front of your chest you meet the ball',
    group: 'body',
    unit: ' cm',
    decimals: 0,
    minSpan: 40,
  },
  set_before_contact: {
    name: 'Foot planted',
    help: 'How long at least one foot is still before you hit',
    group: 'body',
    unit: ' s',
    decimals: 2,
    minSpan: 0.5,
  },
  ball_height: {
    name: 'Ball height',
    help: 'Height above the ground at contact',
    group: 'ball',
    unit: ' m',
    decimals: 2,
    minSpan: 0.6,
  },
  ball_distance: {
    name: 'Ball distance',
    help: 'How far to the side of your hips you meet the ball',
    group: 'ball',
    unit: ' m',
    decimals: 2,
    minSpan: 0.6,
  },
  ball_direction: {
    name: 'Ball direction',
    help: 'Where the ball goes, compared with straight ahead',
    group: 'ball',
    unit: '°',
    decimals: 0,
    minSpan: 40,
  },
}

const round = (value: number, decimals: number) => {
  const rounded = Number(value.toFixed(decimals))
  return (Object.is(rounded, -0) ? 0 : rounded).toFixed(decimals).replace('-', '−')
}

export function formatValue(key: MeasureKey, value: number): string {
  const { unit, decimals } = MEASURES[key]
  if (key === 'ball_direction') {
    const degrees = round(Math.abs(value), decimals)
    if (degrees === '0') return 'Straight'
    return `${degrees}° ${value > 0 ? 'right' : 'left'}`
  }
  return round(value, decimals) + unit
}

/** The good range in words, or null when there is no right answer. */
export function formatRange(key: MeasureKey, low?: number | null, high?: number | null) {
  const { unit, decimals } = MEASURES[key]
  if (low != null && high != null)
    return `${round(low, decimals)} to ${round(high, decimals)}${unit}`
  if (low != null) return `at least ${round(low, decimals)}${unit}`
  if (high != null) return `at most ${round(high, decimals)}${unit}`
  return null
}

export type RangeStatus = 'good' | 'off' | 'not_sure' | 'no_target'

export function rangeStatus(m: Measurement): RangeStatus {
  if (m.certainty === 'not_sure') return 'not_sure'
  if (m.low == null && m.high == null) return 'no_target'
  return (m.low == null || m.value >= m.low) && (m.high == null || m.value <= m.high)
    ? 'good'
    : 'off'
}

/** An axis that holds every value and the good range with some room, covering at least minSpan. */
export function axisFor(key: MeasureKey, values: (number | null | undefined)[]): [number, number] {
  const known = values.filter((value) => value != null)
  const min = Math.min(...known)
  const max = Math.max(...known)
  const span = Math.max((max - min) * 1.25, MEASURES[key].minSpan)
  const middle = (min + max) / 2
  return [middle - span / 2, middle + span / 2]
}
