import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { api } from '../api'
import { CourtPlan } from '../components/CourtPlan'
import { FixList } from '../components/FixList'
import { ErrorNote, Loading, SampleNote } from '../components/Notes'
import { ShotPlayer } from '../components/ShotPlayer'
import { Timeline } from '../components/Timeline'
import { UploadForm } from '../components/UploadForm'
import {
  CAMERA_NAMES,
  formatBytes,
  formatClock,
  formatDay,
  KIND_NAMES,
  plural,
  POSITION_NAMES,
} from '../core/format'
import { rangeStatus } from '../core/measures'
import { clearestExample, SHOT_NAMES, shotTypesIn } from '../core/shots'
import type { Fix, SessionDetail, ShotSummary, ShotType } from '../core/types'
import { useSession } from '../queries'

export function SessionPage() {
  const { id } = useParams()
  const { data: session, error, refetch } = useSession(id)

  if (error) return <ErrorNote error={error} retry={refetch} />
  if (!session) return <Loading />

  return (
    <div className="page">
      <header className="title">
        <h1>{session.title}</h1>
        <p>
          {[
            formatDay(session.recorded_on),
            KIND_NAMES[session.kind],
            CAMERA_NAMES[session.camera_angle],
            `You start ${POSITION_NAMES[session.player_position].toLowerCase()}`,
          ].join(' · ')}
        </p>
      </header>
      {session.is_sample && <SampleNote />}
      {session.status === 'ready' ? (
        // Another session starts with its own first fix
        <Report key={session.id} session={session} />
      ) : (
        <Waiting session={session} />
      )}
      <DeleteSession session={session} />
    </div>
  )
}

function Report({ session }: { session: SessionDetail }) {
  const { shots, fixes } = session
  const sure = fixes.filter((fix) => fix.certainty === 'sure')
  const notSure = fixes.filter((fix) => fix.certainty === 'not_sure')
  const first = fixes[0] ?? null
  const [fix, setFix] = useState<Fix | null>(first)
  const [number, setNumber] = useState(first ? clearestExample(first, shots) : shots[0]?.number)
  const shot = shots.find((candidate) => candidate.number === number)

  function chooseFix(next: Fix) {
    if (next === fix) return setFix(null)
    setFix(next)
    setNumber(clearestExample(next, shots))
  }

  if (!shot) {
    return (
      <>
        <p>No shots were found in this video.</p>
        <MovementFacts movement={session.movement} />
        {session.video && <FullVideo session={session} />}
      </>
    )
  }

  const duration = session.video?.duration_s ?? shots[shots.length - 1].contact_time_s + 5
  return (
    <>
      <div className="split report">
        <div className="sticky">
          <ShotPlayer session={session} number={number} />
          <Timeline
            shots={shots}
            duration={duration}
            selected={number}
            marked={fix?.shot_numbers ?? []}
            onSelect={setNumber}
          />
          <p className="now-showing">
            <span>
              Shot {shot.number}, {SHOT_NAMES[shot.type].toLowerCase()} at{' '}
              {formatClock(shot.contact_time_s)}
            </span>
            <Link to={`/sessions/${session.id}/shots/${shot.number}`}>Open this shot</Link>
          </p>
        </div>
        <div>
          <h2>{sure.length > 0 ? 'What to fix, most important first' : 'Nothing to fix'}</h2>
          {sure.length === 0 && <p>No problem repeated often enough to matter.</p>}
          <FixList fixes={sure} shots={shots} selected={fix} onSelect={chooseFix} />
          {notSure.length > 0 && (
            <>
              <h2>Not sure</h2>
              <p>The camera didn't see enough to be certain about these.</p>
              <FixList fixes={notSure} shots={shots} selected={fix} onSelect={chooseFix} unsure />
            </>
          )}
        </div>
      </div>
      <Shots session={session} marked={fix?.shot_numbers ?? []} />
      {session.video && <FullVideo session={session} />}
    </>
  )
}

function Shots({ session, marked }: { session: SessionDetail; marked: number[] }) {
  const [type, setType] = useState<ShotType | null>(null)
  const { shots } = session
  const listed = type ? shots.filter((shot) => shot.type === type) : shots
  return (
    <section className="shots">
      <h2>All {plural(shots.length, 'shot')}</h2>
      <div className="chips" role="group" aria-label="Show">
        <button type="button" aria-pressed={type === null} onClick={() => setType(null)}>
          All
        </button>
        {shotTypesIn(shots).map((entry) => (
          <button
            key={entry.type}
            type="button"
            aria-pressed={type === entry.type}
            onClick={() => setType(entry.type)}
          >
            {SHOT_NAMES[entry.type]} <span>{entry.count}</span>
          </button>
        ))}
      </div>
      <div className="split shots-split">
        <ul className="rows compact">
          {listed.map((shot) => (
            <li key={shot.number}>
              <Link to={`/sessions/${session.id}/shots/${shot.number}`}>
                <strong>
                  {shot.number}. {SHOT_NAMES[shot.type]}
                </strong>
                <span>
                  {formatClock(shot.contact_time_s)}
                  {shot.type_certainty === 'not_sure' && ', not sure of the shot type'}
                </span>
                <span className="row-end">{describeRange(shot)}</span>
              </Link>
            </li>
          ))}
        </ul>
        <aside>
          <h3>Where you hit from</h3>
          <CourtPlan shots={listed} marked={marked} />
          <MovementFacts movement={session.movement} />
        </aside>
      </div>
    </section>
  )
}

function MovementFacts({ movement }: { movement: SessionDetail['movement'] }) {
  if (!movement) return null
  return (
    <dl className="facts">
      <div>
        <dt>Distance covered</dt>
        <dd>{(movement.distance_m / 1000).toFixed(2)} km</dd>
      </div>
      <div>
        <dt>Time at the net</dt>
        <dd>{Math.round(movement.net_share * 100)}%</dd>
      </div>
    </dl>
  )
}

function describeRange(shot: ShotSummary): string {
  const statuses = shot.measurements.map(rangeStatus)
  const good = statuses.filter((status) => status === 'good').length
  const all = good + statuses.filter((status) => status === 'off').length
  return all ? `${good} of ${all} in range` : 'Position only'
}

function FullVideo({ session }: { session: SessionDetail }) {
  return (
    <section>
      <h2>Your video</h2>
      <video className="full-video" src={api.videoUrl(session.id)} controls playsInline />
    </section>
  )
}

function Waiting({ session }: { session: SessionDetail }) {
  const { status, video } = session
  if (status === 'awaiting_video') {
    return (
      <>
        <div className="note problem">
          <p>The video for this session didn't finish uploading. Choose it again to continue.</p>
        </div>
        <UploadForm session={session} />
      </>
    )
  }
  return (
    <>
      <div className={status === 'failed' ? 'note problem' : 'note'}>
        {status === 'queued' && (
          <p>
            <strong>Your video is saved.</strong> Finding shots and checking form is still being
            built, so there is no report yet. This video will be analysed once that works.
          </p>
        )}
        {status === 'processing' && <p>Your video is being analysed. You can leave this page.</p>}
        {status === 'failed' && <p>This video could not be analysed.</p>}
      </div>
      {video && (
        <>
          <FullVideo session={session} />
          <dl className="facts">
            <div>
              <dt>File</dt>
              <dd>{video.name}</dd>
            </div>
            <div>
              <dt>Size</dt>
              <dd>{formatBytes(video.size_bytes)}</dd>
            </div>
            {video.duration_s != null && (
              <div>
                <dt>Length</dt>
                <dd>{formatClock(video.duration_s)}</dd>
              </div>
            )}
            {video.width && video.height && (
              <div>
                <dt>Picture</dt>
                <dd>
                  {video.width} × {video.height}
                  {video.fps && `, ${Math.round(video.fps)} frames a second`}
                </dd>
              </div>
            )}
          </dl>
          {video.fps != null && video.fps < 49 && (
            <p>
              Fast swings blur at {Math.round(video.fps)} frames a second. Film at 60 next time if
              your phone can.
            </p>
          )}
        </>
      )}
    </>
  )
}

function DeleteSession({ session }: { session: SessionDetail }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const navigate = useNavigate()
  const client = useQueryClient()
  const remove = useMutation({
    mutationFn: () => api.deleteSession(session.id),
    onSuccess: async () => {
      await navigate('/')
      client.removeQueries({ queryKey: ['sessions', session.id] })
      await client.invalidateQueries()
    },
  })
  return (
    <>
      <button type="button" className="quiet danger" onClick={() => dialog.current!.showModal()}>
        Delete this session
      </button>
      <dialog ref={dialog} aria-labelledby="delete-title">
        <h2 id="delete-title">Delete “{session.title}”?</h2>
        <p>
          This deletes the report{session.video && " and the app's copy of the video"}. It can't be
          undone.
        </p>
        {remove.error && <ErrorNote error={remove.error} />}
        <div className="actions">
          <button
            type="button"
            className="button danger"
            onClick={() => remove.mutate()}
            disabled={remove.isPending}
          >
            Delete session
          </button>
          <button type="button" className="button plain" onClick={() => dialog.current!.close()}>
            Keep it
          </button>
        </div>
      </dialog>
    </>
  )
}
