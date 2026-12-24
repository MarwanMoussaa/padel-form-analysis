import { useMemo, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Icon } from '../components/Icon'
import { Empty, ErrorNote, ErrorPage, Loading, SampleNote } from '../components/Notes'
import { PageHead } from '../components/PageHead'
import { PickCard } from '../components/PickCard'
import { describeMoment, PlaybackControls } from '../components/PlaybackControls'
import { RangeTrack } from '../components/RangeTrack'
import { Segmented } from '../components/Segmented'
import { Stage } from '../components/Stage'
import { TypeChips } from '../components/TypeChips'
import { usePlayback } from '../components/usePlayback'
import { CHANGE_GROUPS, CHANGE_NAMES, compareMeasurements, type Change } from '../core/compare'
import { formatClock, formatDay } from '../core/format'
import { formatRange, formatValue, MEASURES } from '../core/measures'
import { alignTo, playerCrop, trackRange } from '../core/pose'
import { bestShot, SHOT_NAMES } from '../core/shots'
import type { History, Measurement, SessionDetail, Shot, ShotType } from '../core/types'
import { useHistory, useSession, useShot, useVideoUrl } from '../queries'

export function ComparePage() {
  const [params, setParams] = useSearchParams()
  const chosen = (params.get('type') as ShotType | null) ?? undefined
  const { data: history, error, refetch } = useHistory(chosen)

  if (error) return <ErrorPage error={error} retry={refetch} />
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
      <PageHead title="Compare your form">
        Both shots are lined up at the moment you hit the ball.
      </PageHead>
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
  const [, setParams] = useSearchParams()

  function swap() {
    const next = new URLSearchParams({ type })
    for (const [name, side] of Object.entries({ a: now, b: then })) {
      next.set(name, side.session!.id)
      next.set(`${name}Shot`, String(side.number))
    }
    setParams(next, { replace: true, preventScrollReset: true })
  }

  const pickers = (
    <div className="pickers">
      <Picker label="Then" tone="then" side={then} history={history} type={type} />
      <button
        type="button"
        className="round"
        aria-label="Swap then and now"
        title="Swap"
        disabled={!then.shot || !now.shot}
        onClick={swap}
      >
        <Icon name="swap" />
      </button>
      <Picker label="Now" tone="now" side={now} history={history} type={type} />
    </div>
  )
  return (
    <>
      {isSample && <SampleNote />}
      {error && <ErrorNote error={error} />}
      {then.session && then.session.id === now.session?.id && then.number === now.number && (
        <p className="note">Both sides show the same shot. Pick another session or shot.</p>
      )}
      {then.session && now.session && then.shot && now.shot ? (
        <Players
          key={`${then.session.id} ${then.shot.number} ${now.session.id} ${now.shot.number}`}
          pickers={pickers}
          then={{ session: then.session, shot: then.shot }}
          now={{ session: now.session, shot: now.shot }}
        />
      ) : (
        pickers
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
  const shot = shots.find((candidate) => candidate.number === number)
  return (
    <div className="picker">
      <span className={`key ${tone}`}>{label}</span>
      <PickCard
        label={`${label}: session`}
        title={session ? formatDay(session.recorded_on) : 'Loading…'}
        text={session?.title}
        value={session?.id ?? ''}
        onChange={pickSession}
      >
        {[...extra, ...history.sessions].map(({ id, recorded_on, title }) => (
          <option key={id} value={id}>
            {formatDay(recorded_on)}, {title}
          </option>
        ))}
      </PickCard>
      <PickCard
        label={`${label}: shot`}
        title={number === undefined ? 'No shot' : `Shot ${number}`}
        text={
          shot && `${formatClock(shot.contact_time_s)}${number === best?.number ? ', best' : ''}`
        }
        value={number ?? ''}
        onChange={(value) => pickShot(Number(value))}
      >
        {shots.map((shot) => (
          <option key={shot.number} value={shot.number}>
            Shot {shot.number}
            {shot.number === best?.number && ' (best)'}, {formatClock(shot.contact_time_s)}
          </option>
        ))}
      </PickCard>
    </div>
  )
}

const LAYOUTS: { value: Layout; label: string }[] = [
  { value: 'beside', label: 'Side by side' },
  { value: 'over', label: 'On top' },
]

type Layout = 'beside' | 'over'

interface Chosen {
  session: SessionDetail
  shot: Shot
}

const BESIDE_ASPECT = 3 / 4
const OVER_ASPECT = 4 / 3

function Players({ then, now, pickers }: { then: Chosen; now: Chosen; pickers: ReactNode }) {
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

  const nowUrl = useVideoUrl(now.session)

  const moment = <output className="over-stage moment">{describeMoment(playback.t)}</output>
  return (
    <div className="report compare">
      <div className="report-left">
        {pickers}
        <div className="player">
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
              video={
                now.session.video
                  ? { url: nowUrl, contactTime: now.shot.contact_time_s }
                  : undefined
              }
              label="Both shots drawn on top of each other"
            >
              {moment}
            </Stage>
          ) : (
            <div className="beside">
              <OneSide chosen={then} tone="then" playback={playback} />
              <OneSide chosen={now} tone="now" playback={playback} />
              {moment}
            </div>
          )}
          <PlaybackControls playback={playback} />
        </div>
        <Segmented label="Layout" options={LAYOUTS} value={layout} onChange={setLayout} />
      </div>
      <Differences then={then} now={now} />
    </div>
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
  const url = useVideoUrl(session)
  return (
    <Stage
      figures={[{ track: shot.track, tone }]}
      hand={session.handedness}
      playback={playback}
      frameAspect={aspectOf(chosen)}
      aspect={BESIDE_ASPECT}
      crop={playerCrop(shot.track, aspectOf(chosen), BESIDE_ASPECT)}
      court={session.court}
      video={session.video ? { url, contactTime: shot.contact_time_s } : undefined}
      label={`${SHOT_NAMES[shot.type]} on ${formatDay(session.recorded_on)}`}
    />
  )
}

function Differences({ then, now }: { then: Chosen; now: Chosen }) {
  const pairs = now.shot.measurements.flatMap((m) => {
    const before = then.shot.measurements.find((other) => other.key === m.key)
    return before ? [{ before, after: m, change: compareMeasurements(before, m) }] : []
  })
  const groups = CHANGE_GROUPS.map(({ name, changes }) => ({
    name,
    pairs: pairs.filter(({ change }) => changes.includes(change)),
  }))
  return (
    <div className="report-right">
      <section className="card">
        <h2>What changed</h2>
        <dl className="stats">
          {groups.slice(0, 3).map((group) => (
            <div key={group.name}>
              <dd>{group.pairs.length}</dd>
              <dt>{group.name.toLowerCase()}</dt>
            </div>
          ))}
        </dl>
        {groups.map(
          (group) =>
            group.pairs.length > 0 && (
              <div key={group.name} className="change-group">
                <h3>{group.name}</h3>
                <ul className="differences">
                  {group.pairs.map((pair) => (
                    <Difference key={pair.after.key} {...pair} />
                  ))}
                </ul>
              </div>
            ),
        )}
      </section>
      <div className="actions">
        <ShotLink chosen={then} tone="then" />
        <ShotLink chosen={now} tone="now" />
      </div>
    </div>
  )
}

function ShotLink({ chosen, tone }: { chosen: Chosen; tone: 'then' | 'now' }) {
  const { session, shot } = chosen
  return (
    <Link className="button plain" to={`/sessions/${session.id}/shots/${shot.number}`}>
      <span className={`key ${tone}`}>
        Open shot {shot.number}, {formatDay(session.recorded_on, 'short')}
      </span>
      <Icon name="right" />
    </Link>
  )
}

interface DifferenceProps {
  before: Measurement
  after: Measurement
  change: Change
}

function Difference({ before, after, change }: DifferenceProps) {
  const range = formatRange(after.key, after.low, after.high)
  return (
    <li>
      <strong>{MEASURES[after.key].name}</strong>
      <span className="values">
        <span className="key then">
          <span className="hidden">Then </span>
          {formatValue(before.key, before.value)}
        </span>
        <span className="key now">
          <span className="hidden">Now </span>
          {formatValue(after.key, after.value)}
        </span>
      </span>
      <RangeTrack
        measure={after.key}
        low={after.low}
        high={after.high}
        marks={[
          { value: before.value, tone: 'then' },
          { value: after.value, tone: 'now' },
        ]}
      />
      <div className="verdict">
        <span>{range ? `Good range ${range}` : MEASURES[after.key].help}</span>
        <b className={change}>{CHANGE_NAMES[change]}</b>
      </div>
    </li>
  )
}
