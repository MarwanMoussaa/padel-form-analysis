import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { api } from '../api'
import { Empty, ErrorNote, Loading, SampleNote } from '../components/Notes'
import { PlaybackControls } from '../components/PlaybackControls'
import { RangeTrack } from '../components/RangeTrack'
import { Segmented } from '../components/Segmented'
import { Stage } from '../components/Stage'
import { TypeChips } from '../components/TypeChips'
import { usePlayback } from '../components/usePlayback'
import { CHANGE_NAMES, compareMeasurements } from '../core/compare'
import { formatClock, formatDay } from '../core/format'
import { formatRange, formatValue, MEASURES } from '../core/measures'
import { alignTo, playerCrop, trackRange } from '../core/pose'
import { bestShot, SHOT_NAMES } from '../core/shots'
import type { History, SessionDetail, Shot, ShotType } from '../core/types'
import { useHistory, useSession, useShot } from '../queries'

export function ComparePage() {
  const [params, setParams] = useSearchParams()
  const chosen = (params.get('type') as ShotType | null) ?? undefined
  const { data: history, error, refetch } = useHistory(chosen)

  if (error) return <ErrorNote error={error} retry={refetch} />
  if (!history) return <Loading />
  const type = chosen ?? history.shot_type
  if (!type) {
    return (
      <Empty title="Compare needs at least one report">
        <p>Once a video is analysed, you can put any two of your shots side by side.</p>
        <Link className="button" to="/new">
          Add a video
        </Link>
      </Empty>
    )
  }
  return (
    <div className="page">
      <header className="title">
        <h1>Compare your form</h1>
        <p>Both shots are lined up at the moment you hit the ball.</p>
      </header>
      <TypeChips
        types={history.shot_types.map((entry) => entry.type)}
        value={type}
        onChange={(next) => setParams({ type: next }, { replace: true, preventScrollReset: true })}
      />
      <Pair history={history} type={type} />
    </div>
  )
}

/** Finds the session and shot for each side, from the address or else a sensible default. */
function Pair({ history, type }: { history: History; type: ShotType }) {
  const { sessions } = history
  const then = useSide('a', sessions[0]?.id, type)
  const now = useSide('b', sessions[sessions.length - 1]?.id, type)
  const error = then.error ?? now.error

  const isSample = then.session?.is_sample || now.session?.is_sample
  return (
    <>
      {isSample && <SampleNote />}
      <div className="pickers">
        <Picker label="Then" tone="then" side={then} history={history} type={type} />
        <Picker label="Now" tone="now" side={now} history={history} type={type} />
      </div>
      {error && <ErrorNote error={error} />}
      {then.session && then.session.id === now.session?.id && then.number === now.number && (
        <p>Both sides show the same shot. Pick another session or shot to compare.</p>
      )}
      {then.session && now.session && then.shot && now.shot ? (
        <Players
          key={`${then.session.id} ${then.shot.number} ${now.session.id} ${now.shot.number}`}
          then={{ session: then.session, shot: then.shot }}
          now={{ session: now.session, shot: now.shot }}
        />
      ) : (
        !error && <Loading />
      )}
    </>
  )
}

interface Side {
  session: SessionDetail | undefined
  number: number | undefined
  shot: Shot | undefined
  error: Error | null
  pickSession: (id: string) => void
  pickShot: (number: number) => void
}

function useSide(name: 'a' | 'b', fallback: string | undefined, type: ShotType): Side {
  const [params, setParams] = useSearchParams()
  const session = useSession(params.get(name) ?? fallback)
  const asked = params.get(`${name}Shot`)
  const number = asked ? Number(asked) : session.data && bestShot(session.data.shots, type)?.number
  const shot = useShot(session.data?.id, number)

  const change = (edit: (next: URLSearchParams) => void) =>
    setParams(
      (current) => {
        const next = new URLSearchParams(current)
        next.set('type', type)
        edit(next)
        return next
      },
      { replace: true, preventScrollReset: true },
    )
  return {
    session: session.data,
    number,
    shot: shot.data,
    error: session.error ?? shot.error,
    pickSession: (id) =>
      change((next) => {
        next.set(name, id)
        next.delete(`${name}Shot`)
      }),
    pickShot: (picked) =>
      change((next) => {
        if (session.data) next.set(name, session.data.id)
        next.set(`${name}Shot`, String(picked))
      }),
  }
}

interface PickerProps {
  label: string
  tone: 'then' | 'now'
  side: Side
  history: History
  type: ShotType
}

function Picker({ label, tone, side, history, type }: PickerProps) {
  const { session, number, pickSession, pickShot } = side
  const shots = session?.shots.filter((shot) => shot.type === type) ?? []
  const best = session && bestShot(session.shots, type)
  // A linked session may be missing from the history, such as a sample next to real results
  const extra = session && !history.sessions.some(({ id }) => id === session.id) ? [session] : []
  return (
    <fieldset className="picker">
      <legend className={`key ${tone}`}>{label}</legend>
      <label>
        <span className="hidden">Session</span>
        <select value={session?.id ?? ''} onChange={(event) => pickSession(event.target.value)}>
          {[...extra, ...history.sessions].map(({ id, recorded_on, title }) => (
            <option key={id} value={id}>
              {formatDay(recorded_on)}, {title}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span className="hidden">Shot</span>
        <select value={number ?? ''} onChange={(event) => pickShot(Number(event.target.value))}>
          {shots.map((shot) => (
            <option key={shot.number} value={shot.number}>
              Shot {shot.number}
              {shot.number === best?.number && ' (best)'}, {formatClock(shot.contact_time_s)}
            </option>
          ))}
        </select>
      </label>
    </fieldset>
  )
}

const LAYOUTS: { value: Layout; label: string }[] = [
  { value: 'beside', label: 'Side by side' },
  { value: 'over', label: 'On top of each other' },
]

type Layout = 'beside' | 'over'

interface Chosen {
  session: SessionDetail
  shot: Shot
}

const BESIDE_ASPECT = 3 / 4
const OVER_ASPECT = 4 / 3

function Players({ then, now }: { then: Chosen; now: Chosen }) {
  const [layout, setLayout] = useState<Layout>('beside')
  const ranges = [trackRange(then.shot.track), trackRange(now.shot.track)]
  const playback = usePlayback([
    Math.max(ranges[0][0], ranges[1][0]),
    Math.min(ranges[0][1], ranges[1][1]),
  ])
  const move = useMemo(
    () => alignTo(now.shot.track, then.shot.track, aspectOf(now), aspectOf(then)),
    [now, then],
  )

  return (
    <>
      <div className="players">
        {layout === 'over' && move ? (
          <Stage
            figures={[
              { track: then.shot.track, tone: 'then', move },
              { track: now.shot.track, tone: 'now' },
            ]}
            hand={now.session.handedness}
            playback={playback}
            frameAspect={aspectOf(now)}
            aspect={OVER_ASPECT}
            crop={playerCrop(now.shot.track, aspectOf(now), OVER_ASPECT)}
            label="Both shots drawn on top of each other"
          />
        ) : (
          <div className="beside">
            <OneSide chosen={then} tone="then" playback={playback} />
            <OneSide chosen={now} tone="now" playback={playback} />
          </div>
        )}
        <PlaybackControls playback={playback} />
        <Segmented label="Layout" options={LAYOUTS} value={layout} onChange={setLayout} />
      </div>
      <Differences then={then.shot} now={now.shot} />
    </>
  )
}

const aspectOf = ({ session }: Chosen) => session.frame_aspect ?? 16 / 9

interface OneSideProps {
  chosen: Chosen
  tone: 'then' | 'now'
  playback: ReturnType<typeof usePlayback>
}

function OneSide({ chosen, tone, playback }: OneSideProps) {
  const { session, shot } = chosen
  const day = formatDay(session.recorded_on)
  return (
    <figure>
      <Stage
        figures={[{ track: shot.track, tone }]}
        hand={session.handedness}
        playback={playback}
        frameAspect={aspectOf(chosen)}
        aspect={BESIDE_ASPECT}
        crop={playerCrop(shot.track, aspectOf(chosen), BESIDE_ASPECT)}
        court={session.court}
        video={
          session.video
            ? { url: api.videoUrl(session.id), contactTime: shot.contact_time_s }
            : undefined
        }
        label={`${SHOT_NAMES[shot.type]} on ${day}`}
      />
      <figcaption>
        <span className={`key ${tone}`}>{day}</span>
        <Link to={`/sessions/${session.id}/shots/${shot.number}`}>Shot {shot.number}</Link>
      </figcaption>
    </figure>
  )
}

function Differences({ then, now }: { then: Shot; now: Shot }) {
  const pairs = now.measurements.flatMap((m) => {
    const before = then.measurements.find((other) => other.key === m.key)
    return before ? [{ before, after: m, change: compareMeasurements(before, m) }] : []
  })
  return (
    <section>
      <h2>What changed</h2>
      <ul className="differences">
        {pairs.map(({ before, after, change }) => {
          const range = formatRange(after.key, after.low, after.high)
          return (
            <li key={after.key}>
              <div className="measure-name">
                <strong>{MEASURES[after.key].name}</strong>
                <span>{range ? `Good range ${range}` : MEASURES[after.key].help}</span>
              </div>
              <div className="values">
                <span className="key then">
                  <span className="hidden">Then </span>
                  {formatValue(before.key, before.value)}
                </span>
                <span className="key now">
                  <span className="hidden">Now </span>
                  {formatValue(after.key, after.value)}
                </span>
              </div>
              <RangeTrack
                measure={after.key}
                low={after.low}
                high={after.high}
                marks={[
                  { value: before.value, tone: 'then' },
                  { value: after.value, tone: 'now' },
                ]}
              />
              <span className={`change ${change}`}>{CHANGE_NAMES[change]}</span>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
