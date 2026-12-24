import type { Fix, Measurement, SessionDetail, Shot, Track } from '../core/types'

/** A body standing still, 0.2 wide and 0.4 high, and a ball that turns around at contact. */
export function track(left = 0.4): Track {
  const pose = Array.from({ length: 17 }, (_, i): [number, number, number] => [
    left + (i % 2 ? 0 : 0.2),
    0.3 + (i / 16) * 0.4,
    0.9,
  ])
  const frame = (x: number, y: number) => ({ pose, ball: [x, y] as [number, number] })
  return { fps: 10, contact_frame: 1, frames: [frame(0.5, 0.1), frame(0.7, 0.3), frame(0.5, 0.2)] }
}

export function elbow(value: number, certainty: Measurement['certainty'] = 'sure'): Measurement {
  return { key: 'elbow_angle', value, low: 140, high: 170, certainty }
}

export function shot(number: number, value: number, type: Shot['type'] = 'bandeja'): Shot {
  return {
    number,
    type,
    type_certainty: 'sure',
    contact_time_s: number * 10,
    court_x: 5,
    court_y: 5,
    measurements: [elbow(value)],
    track: track(),
  }
}

export function fix(title: string, shot_numbers: number[], changes: Partial<Fix> = {}): Fix {
  return {
    shot_type: 'bandeja',
    measure: 'elbow_angle',
    title,
    why: `Why: ${title}`,
    how: `How: ${title}`,
    certainty: 'sure',
    shot_numbers,
    ...changes,
  }
}

export function session(changes: Partial<SessionDetail> = {}): SessionDetail {
  const shots = changes.shots ?? []
  const fixes = changes.fixes ?? []
  return {
    id: 's1',
    title: 'Tuesday drills',
    recorded_on: '2026-12-15',
    kind: 'training',
    camera_angle: 'back',
    player_position: 'near_left',
    handedness: 'right',
    height_cm: null,
    focus: 'everything',
    shot_types: [],
    status: 'ready',
    is_sample: false,
    video: null,
    frame_aspect: 16 / 9,
    court: null,
    movement: null,
    shot_count: shots.length,
    fix_count: fixes.length,
    ...changes,
    shots,
    fixes,
  }
}
