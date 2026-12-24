import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { api } from '../api'
import { CourtPlan } from '../components/CourtPlan'
import { FixList } from '../components/FixList'
import { Icon } from '../components/Icon'
import { Meter } from '../components/Meter'
import { ErrorNote, ErrorPage, Loading, SampleNote } from '../components/Notes'
import { PageHead } from '../components/PageHead'
import { Segmented } from '../components/Segmented'
import { ShotPlayer } from '../components/ShotPlayer'
import { Timeline } from '../components/Timeline'
import { UploadForm } from '../components/UploadForm'
import {
  CAMERA_NAMES,
  formatBytes,
  formatClock,
  formatDay,
  formatShare,
  KIND_NAMES,
  plural,
  POSITION_NAMES,
} from '../core/format'
import { clearestExample, countInRange, shareInRange, SHOT_NAMES, shotTypesIn } from '../core/shots'
import type { Fix, SessionDetail, ShotSummary, ShotType } from '../core/types'
import { useSession, useVideoUrl } from '../queries'

export function SessionPage() {
  const { id } = useParams()
  const { data: session, error, refetch } = useSession(id)

  if (error) return <ErrorPage error={error} retry={refetch} />
  if (!session) return <Loading />

  return (
    <div className="page">
      <PageHead
        title={session.title}
        back={{ to: '/', label: 'All sessions' }}
        actions={session.shots.length > 0 && <Stats session={session} />}
      >
        {[
          formatDay(session.recorded_on),
          KIND_NAMES[session.kind],
          CAMERA_NAMES[session.camera_angle],
          `You start ${POSITION_NAMES[session.player_position].toLowerCase()}`,
        ].join(' · ')}
      </PageHead>
      {session.is_sample && <SampleNote />}
      {session.status === 'ready' ? <Report session={session} /> : <Waiting session={session} />}
      <DeleteSession session={session} />
    </div>
  )
}

function Stats({ session }: { session: SessionDetail }) {
  const { shots, fixes } = session
  const share = shareInRange(shots)
  const notSure = fixes.filter((fix) => fix.certainty === 'not_sure').length
  return (
    <dl className="stats card">
      <div>
        <dd>{fixes.length - notSure}</dd>
        <dt>to fix{notSure > 0 && `, ${notSure} not sure`}</dt>
      </div>
      {share !== null && (
        <div>
          <dd>{formatShare(share)}</dd>
          <dt>in the good range</dt>
        </div>
      )}
      <div>
        <dd>{shots.length}</dd>
        <dt>shots found</dt>
      </div>
    </dl>
  )
}

const VIEWS = ['fixes', 'shots', 'court'] as const
type View = (typeof VIEWS)[number]

/** What the reader is looking at. It lives in the address, so going back returns to it. */
function useReportView({ fixes, shots }: SessionDetail) {
  const [params, setParams] = useSearchParams()
  const change = (edit: Record<string, string | null>) =>
    setParams(
      (current) => {
        const next = new URLSearchParams(current)
        for (const [key, value] of Object.entries(edit)) {
          if (value === null) next.delete(key)
          else next.set(key, value)
        }
        return next
      },
      { replace: true, preventScrollReset: true },
    )

  const view = VIEWS.find((name) => name === params.get('view')) ?? 'fixes'
  const rank = params.get('fix')
  // The first fix starts open. "none" means the reader closed it
  const fix = rank === 'none' ? null : (fixes[Number(rank ?? 1) - 1] ?? fixes[0] ?? null)
  const asked = shots.find((shot) => shot.number === Number(params.get('shot')))
  const shot =
    asked ?? shots.find((s) => s.number === (fix ? clearestExample(fix, shots) : shots[0].number))

  return {
    view,
    fix,
    shot,
    setView: (next: View) => change({ view: next }),
    setShot: (number: number) => change({ shot: String(number) }),
    /** Opens a fix at its clearest example, or closes it and leaves the player where it is. */
    toggleFix: (next: Fix) =>
      next === fix
        ? change({ fix: 'none', shot: String(shot!.number) })
        : change({ fix: String(fixes.indexOf(next) + 1), shot: null }),
  }
}

function Report({ session }: { session: SessionDetail }) {
  const { shots, fixes } = session
  const { view, fix, shot, setView, setShot, toggleFix } = useReportView(session)
  const sure = fixes.filter((fix) => fix.certainty === 'sure')
  const notSure = fixes.filter((fix) => fix.certainty === 'not_sure')
  const marked = fix?.shot_numbers ?? []

  if (!shot) {
    return (
      <section className="card">
        <h2>No shots were found in this video</h2>
        <MovementFacts movement={session.movement} />
        {session.video && <FullVideo session={session} />}
      </section>
    )
  }

  const index = shots.indexOf(shot)
  const duration = session.video?.duration_s ?? shots[shots.length - 1].contact_time_s + 5
  return (
    <>
      <div className="report">
        <div className="report-left">
          <ShotPlayer session={session} number={shot.number} />
          <div className="card now-showing">
            <div className="now-line">
              <StepButton shot={shots[index - 1]} direction="Previous" onSelect={setShot} />
              <p>
                <strong>
                  Shot {shot.number}, {SHOT_NAMES[shot.type].toLowerCase()} at{' '}
                  {formatClock(shot.contact_time_s)}
                </strong>
                <Link to={`/sessions/${session.id}/shots/${shot.number}`}>
                  See its measurements
                </Link>
              </p>
              <StepButton shot={shots[index + 1]} direction="Next" onSelect={setShot} />
            </div>
            <Timeline
              shots={shots}
              duration={duration}
              selected={shot.number}
              marked={marked}
              onSelect={setShot}
            />
          </div>
        </div>
        <div className="report-right">
          <Segmented
            label="Show"
            value={view}
            onChange={setView}
            options={[
              { value: 'fixes', label: 'Fixes', count: fixes.length },
              { value: 'shots', label: 'Shots', count: shots.length },
              { value: 'court', label: 'On court' },
            ]}
          />
          {view === 'fixes' && (
            <>
              {(sure.length > 0 || notSure.length === 0) && (
                <section className="card">
                  <h2>
                    {sure.length > 0 ? 'What to fix, most important first' : 'Nothing to fix'}
                  </h2>
                  {sure.length === 0 && <p>No problem repeated often enough to matter.</p>}
                  <FixList fixes={sure} shots={shots} selected={fix} onSelect={toggleFix} />
                </section>
              )}
              {notSure.length > 0 && (
                <section className="card">
                  <h2>Not sure</h2>
                  <p className="soft">
                    These may need work, most important first. Either the camera didn't see enough,
                    or the limit behind the tip hasn't been checked on real videos yet.
                  </p>
                  <FixList
                    fixes={notSure}
                    shots={shots}
                    selected={fix}
                    onSelect={toggleFix}
                    unsure
                  />
                </section>
              )}
            </>
          )}
          {view === 'shots' && <ShotList session={session} />}
          {view === 'court' && (
            <section className="card on-court">
              <CourtPlan shots={shots} marked={marked} />
              <div>
                <h2>Where you hit from</h2>
                <ul className="plan-key">
                  {fix && <li className="marked">Shots with “{fix.title}”</li>}
                  <li>{fix ? 'Your other shots' : 'Your shots'}</li>
                </ul>
                <MovementFacts movement={session.movement} />
              </div>
            </section>
          )}
        </div>
      </div>
      {session.video && (
        <section className="card">
          <FullVideo session={session} />
        </section>
      )}
    </>
  )
}

interface StepButtonProps {
  shot: ShotSummary | undefined
  direction: 'Previous' | 'Next'
  onSelect: (number: number) => void
}

function StepButton({ shot, direction, onSelect }: StepButtonProps) {
  return (
    <button
      type="button"
      className="round"
      aria-label={`${direction} shot`}
      disabled={!shot}
      onClick={() => onSelect(shot!.number)}
    >
      <Icon name={direction === 'Next' ? 'right' : 'left'} />
    </button>
  )
}

/** A full match has hundreds of shots, so the list opens in parts. */
const PART = 30

function ShotList({ session }: { session: SessionDetail }) {
  const [type, setType] = useState<ShotType | null>(null)
  const [limit, setLimit] = useState(PART)
  const { shots } = session
  const listed = type ? shots.filter((shot) => shot.type === type) : shots
  return (
    <section className="card">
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
            {SHOT_NAMES[entry.type]} <small>{entry.count}</small>
          </button>
        ))}
      </div>
      <ul className="rows">
        {listed.slice(0, limit).map((shot) => (
          <li key={shot.number}>
            <ShotRow session={session} shot={shot} />
          </li>
        ))}
      </ul>
      {listed.length > limit && (
        <button type="button" className="button plain" onClick={() => setLimit(limit + PART)}>
          Show {Math.min(PART, listed.length - limit)} more
        </button>
      )}
    </section>
  )
}

function ShotRow({ session, shot }: { session: SessionDetail; shot: ShotSummary }) {
  const { good, all } = countInRange([shot])
  return (
    <Link to={`/sessions/${session.id}/shots/${shot.number}`}>
      <span className="number">{shot.number}</span>
      <span className="row-main">
        <strong>{SHOT_NAMES[shot.type]}</strong>
        <span>
          {formatClock(shot.contact_time_s)}
          {shot.type_certainty === 'not_sure' && ', not sure of the shot type'}
        </span>
      </span>
      <span className="row-end">
        {all
          ? `${good} of ${all} in range`
          : shot.measurements.length > 0
            ? 'Not judged'
            : 'Position only'}
        {all > 0 && <Meter share={good / all} />}
      </span>
      <Icon name="right" />
    </Link>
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
        <dd>{formatShare(movement.net_share)}</dd>
      </div>
    </dl>
  )
}

function FullVideo({ session }: { session: SessionDetail }) {
  return (
    <div className="full-video">
      <h2>Your video</h2>
      <video src={useVideoUrl(session)} controls playsInline />
    </div>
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
        <section className="card">
          <UploadForm session={session} />
        </section>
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
        <section className="card">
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
        </section>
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
          This deletes the report
          {session.video && !session.is_sample && " and the app's copy of the video"}. It can't be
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
