import { useEffect, useRef, useState, type ReactNode } from 'react'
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
  /** The recording. Its address may take a moment to arrive. */
  video?: { url: string | undefined; contactTime: number }
  label: string
  /** Laid over the picture. */
  children?: ReactNode
}

/** Draws the body and ball of one or two shots, over the video or over the found court lines. */
export function Stage(props: Props) {
  const { figures, hand, playback, frameAspect, aspect, crop = FULL_FRAME, court, video } = props
  // The lines follow the frame that is on screen, because a video never keeps exact time
  const [videoTime, setVideoTime] = useState<number | null>(null)
  const t = video && videoTime !== null ? videoTime : playback.t
  // Drawing units: the frame is 1000 high
  const at = ([x, y]: Point): Point => [x * frameAspect * 1000, y * 1000]
  const path = (points: Point[]) => points.map((p) => at(p).join()).join(' ')
  const view = [crop.x * frameAspect, crop.y, crop.width * frameAspect, crop.height]

  return (
    <div className="stage" style={{ aspectRatio: aspect }}>
      {video && (
        <StageVideo
          {...video}
          fps={figures[figures.length - 1].track.fps}
          playback={playback}
          crop={crop}
          onFrame={setVideoTime}
        />
      )}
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
            t={t}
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
  url: string | undefined
  contactTime: number
  fps: number
  playback: Playback
  crop: Crop
  /** Called with the moment of every frame that appears, in seconds from contact. */
  onFrame: (t: number) => void
}

/** The recording, kept in step with the shared clock. */
function StageVideo({ url, contactTime, fps, playback, crop, onFrame }: StageVideoProps) {
  const ref = useRef<HTMLVideoElement>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'failed'>('loading')
  const { t, playing, rate } = playback
  // The middle of the frame, because its very start can round down to the frame before
  const time = contactTime + t + 0.5 / fps

  useEffect(() => {
    const video = ref.current!
    if (!('requestVideoFrameCallback' in video)) return
    let next = video.requestVideoFrameCallback(function appeared(_, { mediaTime }) {
      onFrame(Math.round((mediaTime - contactTime) * fps) / fps)
      next = video.requestVideoFrameCallback(appeared)
    })
    return () => video.cancelVideoFrameCallback(next)
  }, [contactTime, fps, onFrame])

  useEffect(() => {
    const video = ref.current!
    video.playbackRate = rate
    if (playing) void video.play().catch(() => {})
    else video.pause()
  }, [playing, rate, url])

  useEffect(() => {
    const video = ref.current!
    // While playing, only correct a visible drift. Seeking on every frame would stutter.
    const allowed = playing ? Math.max(0.1 * rate, 0.04) : 0.001
    if (Math.abs(video.currentTime - time) > allowed) video.currentTime = time
  }, [time, playing, rate])

  return (
    <>
      {state !== 'ready' && (
        <p className="over-stage video-state" role="status">
          {state === 'loading' ? 'Loading the video…' : "This browser can't play the video"}
        </p>
      )}
      <video
        ref={ref}
        src={url}
        muted
        playsInline
        preload="auto"
        onLoadedMetadata={(event) => {
          // A new source forgets the speed
          event.currentTarget.playbackRate = rate
          event.currentTarget.currentTime = time
        }}
        onLoadedData={() => setState('ready')}
        onSeeked={() => setState('ready')}
        onError={() => setState('failed')}
        style={{
          width: `${100 / crop.width}%`,
          height: `${100 / crop.height}%`,
          left: `${(-crop.x / crop.width) * 100}%`,
          top: `${(-crop.y / crop.height) * 100}%`,
        }}
      />
    </>
  )
}
