import type { Point, Track } from './types'

/** Order of the 17 COCO keypoints. */
export const JOINT = {
  nose: 0,
  leftShoulder: 5,
  rightShoulder: 6,
  leftElbow: 7,
  rightElbow: 8,
  leftWrist: 9,
  rightWrist: 10,
  leftHip: 11,
  rightHip: 12,
  leftKnee: 13,
  rightKnee: 14,
  leftAnkle: 15,
  rightAnkle: 16,
} as const

const LEFT_ARM: [number, number][] = [
  [JOINT.leftShoulder, JOINT.leftElbow],
  [JOINT.leftElbow, JOINT.leftWrist],
]
const RIGHT_ARM: [number, number][] = [
  [JOINT.rightShoulder, JOINT.rightElbow],
  [JOINT.rightElbow, JOINT.rightWrist],
]
export const ARMS = { left: LEFT_ARM, right: RIGHT_ARM }
export const TRUNK_AND_LEGS: [number, number][] = [
  [JOINT.leftShoulder, JOINT.rightShoulder],
  [JOINT.leftShoulder, JOINT.leftHip],
  [JOINT.rightShoulder, JOINT.rightHip],
  [JOINT.leftHip, JOINT.rightHip],
  [JOINT.leftHip, JOINT.leftKnee],
  [JOINT.leftKnee, JOINT.leftAnkle],
  [JOINT.rightHip, JOINT.rightKnee],
  [JOINT.rightKnee, JOINT.rightAnkle],
]

/** Joints below this confidence are not drawn. */
const MIN_CONFIDENCE = 0.3

/** One moment: joints that were not seen are null. */
export interface Moment {
  joints: (Point | null)[] | null
  ball: Point | null
}

const mix = (a: number, b: number, k: number) => a + (b - a) * k

/** Seconds from contact to the first and last frame. */
export function trackRange(track: Track): [number, number] {
  return [
    -track.contact_frame / track.fps,
    (track.frames.length - 1 - track.contact_frame) / track.fps,
  ]
}

/** Body and ball at `t` seconds from contact, blended between frames so slow motion is smooth. */
export function momentAt(track: Track, t: number): Moment {
  const position = Math.min(
    Math.max(t * track.fps + track.contact_frame, 0),
    track.frames.length - 1,
  )
  // Whole frames are used as they are: at contact the ball changes direction.
  const index = Math.floor(position + 1e-6)
  const k = Math.max(position - index, 0)
  const from = track.frames[index]
  const to = track.frames[Math.min(index + 1, track.frames.length - 1)]

  let joints: Moment['joints'] = null
  if (from.pose) {
    joints = from.pose.map(([x, y, confidence], joint) => {
      if (confidence < MIN_CONFIDENCE) return null
      const next = to.pose?.[joint]
      if (!next || next[2] < MIN_CONFIDENCE) return [x, y]
      return [mix(x, next[0], k), mix(y, next[1], k)]
    })
  }
  let ball: Point | null = from.ball ? [from.ball[0], from.ball[1]] : null
  if (from.ball && to.ball) {
    ball = [mix(from.ball[0], to.ball[0], k), mix(from.ball[1], to.ball[1], k)]
  }
  return { joints, ball }
}

/** Ball positions seen up to `t`, oldest first. */
export function ballTrail(track: Track, t: number): Point[] {
  const last = t * track.fps + track.contact_frame + 1e-6
  return track.frames
    .filter((frame, i) => i <= last && frame.ball)
    .map((frame) => [frame.ball![0], frame.ball![1]])
}

/** A window onto the frame, in fractions of its width and height. */
export interface Crop {
  x: number
  y: number
  width: number
  height: number
}

export const FULL_FRAME: Crop = { x: 0, y: 0, width: 1, height: 1 }

/**
 * A window that keeps the player in view for the whole shot, with room for the racket and ball.
 * `aspect` is the width divided by the height that the window has on screen, and the window always
 * matches it. When it has to be larger than the frame, it reaches past the edges and leaves bars.
 */
export function playerCrop(track: Track, frameAspect: number, aspect: number): Crop {
  const xs: number[] = []
  const ys: number[] = []
  for (const frame of track.frames) {
    for (const [x, y, confidence] of frame.pose ?? []) {
      if (confidence < MIN_CONFIDENCE) continue
      xs.push(x)
      ys.push(y)
    }
  }
  const contactBall = track.frames[track.contact_frame].ball
  if (xs.length === 0) {
    xs.push(0, 1)
    ys.push(0, 1)
  } else if (contactBall) {
    xs.push(contactBall[0])
    ys.push(contactBall[1])
  }

  const [left, right] = [Math.min(...xs), Math.max(...xs)]
  const [top, bottom] = [Math.min(...ys), Math.max(...ys)]
  const wanted = (from: number, to: number) => Math.min((to - from) * 1.3, 1)
  // Work in units of frame height, then turn the width back into a fraction of the frame
  const height = Math.max(wanted(top, bottom), (wanted(left, right) * frameAspect) / aspect)
  const width = (height * aspect) / frameAspect
  const place = (middle: number, size: number) =>
    size >= 1 ? (1 - size) / 2 : Math.min(Math.max(middle - size / 2, 0), 1 - size)
  return {
    x: place((left + right) / 2, width),
    y: place((top + bottom) / 2, height),
    width,
    height,
  }
}

/**
 * Moves and scales one body onto another, so two shots can be drawn on top of each other. Lines
 * up the middle of the hips at contact and matches the length from hips to shoulders.
 */
export function alignTo(target: Track, source: Track, targetAspect: number, sourceAspect: number) {
  const a = trunk(target, targetAspect)
  const b = trunk(source, sourceAspect)
  if (!a || !b) return null
  const k = a.length / b.length
  return ([x, y]: Point): Point => [
    (a.hips[0] + (x * sourceAspect - b.hips[0]) * k) / targetAspect,
    a.hips[1] + (y - b.hips[1]) * k,
  ]
}

function trunk(track: Track, aspect: number) {
  const { joints } = momentAt(track, 0)
  const middle = (i: number, j: number): Point | null => {
    const a = joints?.[i]
    const b = joints?.[j]
    return a && b ? [((a[0] + b[0]) / 2) * aspect, (a[1] + b[1]) / 2] : null
  }
  const hips = middle(JOINT.leftHip, JOINT.rightHip)
  const shoulders = middle(JOINT.leftShoulder, JOINT.rightShoulder)
  if (!hips || !shoulders) return null
  const length = Math.hypot(hips[0] - shoulders[0], hips[1] - shoulders[1])
  return length > 0 ? { hips, length } : null
}
