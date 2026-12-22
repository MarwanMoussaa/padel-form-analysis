import { useEffect, useRef, type ReactNode } from 'react'
import {
  ARMS,
  ballTrail,
  FULL_FRAME,
  JOINT,
  momentAt,
  TRUNK_AND_LEGS,
  type Crop,
} from '../core/pose'
import type { CourtMap, Handedness, Point, Track } from '../core/types'
import type { Playback } from './usePlayback'

export interface Figure {
  track: Track
  /** Colours the whole body, to tell two shots apart. Without it the hitting arm stands out. */
  tone?: 'then' | 'now'
  /** Moves the body before drawing, to lay one shot over another. */
  move?: (point: Point) => Point
}

interface Props {
  figures: Figure[]
  hand: Handedness
  playback: Playback
  /** Width divided by height of the recorded frame. */
  frameAspect: number
  /** Width divided by height on screen. */
  aspect: number
  crop?: Crop
  court?: CourtMap | null
  video?: { url: string; contactTime: number }
  label: string
  /** Laid over the picture. */
  children?: ReactNode
}

/** Draws the body and ball of one or two shots, over the video or over the found court lines. */
export function Stage(props: Props) {
  const { figures, hand, playback, frameAspect, aspect, crop = FULL_FRAME, court, video } = props
  // Drawing units: the frame is 1000 high
  const at = ([x, y]: Point): Point => [x * frameAspect * 1000, y * 1000]
  const path = (points: Point[]) => points.map((p) => at(p).join()).join(' ')
  const view = [crop.x * frameAspect, crop.y, crop.width * frameAspect, crop.height]

  return (
    <div className="stage" style={{ aspectRatio: aspect }}>
      {video && <StageVideo {...video} playback={playback} crop={crop} />}
      <svg viewBox={view.map((n) => n * 1000).join(' ')} role="img" aria-label={props.label}>
        {court && !video && (
          <g className="court">
            <polygon className="floor" points={path(court.floor as Point[])} />
            {court.lines.map((line, i) => (
              <polyline key={i} points={path(line as Point[])} />
            ))}
            <polygon className="net" points={path(court.net as Point[])} />
          </g>
        )}
        {figures.map((figure, i) => (
          <Body
            key={i}
            figure={figure}
            hand={hand}
            t={playback.t}
            at={at}
            close={crop.height < 0.6}
            shadow={!video}
          />
        ))}
      </svg>
      {/* A larger target for the play button, which keyboards and screen readers already have */}
      <button
        type="button"
        className="stage-tap"
        tabIndex={-1}
        aria-hidden="true"
        onClick={playback.toggle}
      />
      {props.children}
    </div>
  )
}

interface BodyProps {
  figure: Figure
  hand: Handedness
  t: number
  at: (point: Point) => Point
  close: boolean
  shadow: boolean
}

function Body({ figure, hand, t, at, close, shadow }: BodyProps) {
  const place = (point: Point) => at(figure.move ? figure.move(point) : point)
  const { joints, ball } = momentAt(figure.track, t)
  const points = joints?.map((joint) => joint && place(joint))
  const line = (pairs: [number, number][]) =>
    pairs
      .map(([a, b]) => [points?.[a], points?.[b]])
      .filter(([a, b]) => a && b)
      .map(([a, b]) => `M${a!.join()}L${b!.join()}`)
      .join('')
  const middle = (a: number, b: number): Point | null => {
    const [p, q] = [points?.[a], points?.[b]]
    return p && q ? [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2] : null
  }

  const nose = points?.[JOINT.nose]
  const shoulders = middle(JOINT.leftShoulder, JOINT.rightShoulder)
  const hips = middle(JOINT.leftHip, JOINT.rightHip)
  const feet = middle(JOINT.leftAnkle, JOINT.rightAnkle)
  const trunk = shoulders && hips ? Math.hypot(shoulders[0] - hips[0], shoulders[1] - hips[1]) : 0
  const trail = ballTrail(figure.track, t).slice(-9).map(place)
  if (ball) trail.push(place(ball))
  const ballAt = ball && place(ball)

  return (
    <g className={`body ${figure.tone ?? 'single'} ${close ? 'close' : 'far'}`}>
      {shadow && feet && trunk > 0 && (
        <ellipse className="shadow" cx={feet[0]} cy={feet[1]} rx={trunk * 0.62} ry={trunk * 0.16} />
      )}
      {trail.length > 1 && <polyline className="trail" points={trail.join(' ')} />}
      <path
        className="limb"
        d={line(TRUNK_AND_LEGS) + line(ARMS[hand === 'left' ? 'right' : 'left'])}
      />
      <path className="limb hitting" d={line(ARMS[hand === 'left' ? 'left' : 'right'])} />
      {nose && shoulders && trunk > 0 && (
        <>
          <path className="limb" d={`M${shoulders.join()}L${nose.join()}`} />
          <circle className="head" cx={nose[0]} cy={nose[1]} r={trunk * 0.2} />
        </>
      )}
      {ballAt && <path className="ball" d={`M${ballAt.join()}h0.01`} />}
    </g>
  )
}

interface StageVideoProps {
  url: string
  contactTime: number
  playback: Playback
  crop: Crop
}

/** The recording, kept in step with the shared clock. */
function StageVideo({ url, contactTime, playback, crop }: StageVideoProps) {
  const ref = useRef<HTMLVideoElement>(null)
  const { t, playing, rate } = playback
  const time = contactTime + t

  useEffect(() => {
    const video = ref.current!
    video.playbackRate = rate
    if (playing) void video.play().catch(() => {})
    else video.pause()
  }, [playing, rate])

  useEffect(() => {
    const video = ref.current!
    // While playing, only correct a visible drift. Seeking on every frame would stutter.
    if (Math.abs(video.currentTime - time) > (playing ? 0.1 : 0.001)) video.currentTime = time
  }, [time, playing])

  return (
    <video
      ref={ref}
      src={url}
      muted
      playsInline
      preload="auto"
      onLoadedMetadata={(event) => (event.currentTarget.currentTime = time)}
      style={{
        width: `${100 / crop.width}%`,
        height: `${100 / crop.height}%`,
        left: `${(-crop.x / crop.width) * 100}%`,
        top: `${(-crop.y / crop.height) * 100}%`,
      }}
    />
  )
}
