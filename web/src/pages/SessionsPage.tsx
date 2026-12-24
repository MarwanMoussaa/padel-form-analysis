import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../api'
import { CourtPicture } from '../components/CourtPicture'
import { Icon } from '../components/Icon'
import { Meter } from '../components/Meter'
import { ErrorNote, ErrorPage, Loading, SampleNote } from '../components/Notes'
import { ShotPlayer } from '../components/ShotPlayer'
import { formatDay, formatShare, KIND_NAMES, plural } from '../core/format'
import { clearestExample, SHOT_NAMES, shareInRange, shotTypesIn } from '../core/shots'
import type { SessionDetail, SessionSummary } from '../core/types'
import { useSession, useSessions } from '../queries'

const STATUS_NAMES: Record<SessionSummary['status'], string> = {
  awaiting_video: 'Video missing',
  queued: 'Waiting for analysis',
  processing: 'Being analysed',
  ready: 'Ready',
  failed: 'Analysis failed',
}

export function SessionsPage() {
  const { data: sessions, error, refetch } = useSessions()
  // Real results come first, so samples never hide them
  const ready = sessions?.filter((session) => session.status === 'ready') ?? []
  const newest = ready.find((session) => !session.is_sample) ?? ready[0]
  const latest = useSession(newest?.id)

  if (error) return <ErrorPage error={error} retry={refetch} />
  if (!sessions || (newest && latest.isPending)) return <Loading />
  if (sessions.length === 0) return <Welcome />

  return (
    <div className="page">
      {sessions.some((session) => session.is_sample) && <SampleNote />}
      {latest.data && <Latest session={latest.data} />}
      <div className="home-lists">
        <section className="card">
          <h2>All sessions</h2>
          <ul className="rows">
            {sessions.map((session) => (
              <li key={session.id}>
                <SessionRow session={session} />
              </li>
            ))}
          </ul>
        </section>
        {latest.data && latest.data.shots.length > 0 && <ByShot session={latest.data} />}
      </div>
    </div>
  )
}

function SessionRow({ session }: { session: SessionSummary }) {
  const [day, month] = formatDay(session.recorded_on, 'short').split(' ')
  return (
    <Link to={`/sessions/${session.id}`}>
      <span className="day">
        <b>{day}</b>
        {month}
      </span>
      <span className="row-main">
        <strong>{session.title}</strong>
        <span>
          {KIND_NAMES[session.kind]}
          {session.status === 'ready' && `, ${plural(session.shot_count, 'shot')}`}
          {session.is_sample && ', sample'}
        </span>
      </span>
      {session.status === 'ready' ? (
        <span className={session.fix_count > 0 ? 'tag off' : 'tag good'}>
          {plural(session.fix_count, 'fix', 'fixes')}
        </span>
      ) : (
        <span className="tag">{STATUS_NAMES[session.status]}</span>
      )}
      <Icon name="right" />
    </Link>
  )
}

function Latest({ session }: { session: SessionDetail }) {
  // Fixes keep their place in the report, so a link can open the right one
  const fixes = session.fixes.map((fix, i) => ({
    ...fix,
    link: `/sessions/${session.id}?fix=${i + 1}`,
  }))
  const sure = fixes.filter((fix) => fix.certainty === 'sure')
  const [first, ...others] = (sure.length > 0 ? sure : fixes).slice(0, 3)
  const number = first ? clearestExample(first, session.shots) : session.shots[0]?.number
  return (
    <section className="panel latest">
      <div className="latest-text">
        <p>
          {session.title}, {formatDay(session.recorded_on)}
        </p>
        <h1>{first ? first.title : 'Nothing to fix here'}</h1>
        {first && (
          <>
            <p className="latest-how">{first.how}</p>
            <p>
              {first.certainty === 'sure' ? 'Your most important fix,' : 'Not sure yet, but'} seen
              in {first.shot_numbers.length} of{' '}
              {plural(
                session.shots.filter((shot) => shot.type === first.shot_type).length,
                SHOT_NAMES[first.shot_type].toLowerCase(),
              )}
              .
            </p>
          </>
        )}
        <Link className="button light" to={first ? first.link : `/sessions/${session.id}`}>
          See the full report
        </Link>
        {others.length > 0 && (
          <div className="after">
            <h2>After that</h2>
            <ul>
              {others.map((fix) => (
                <li key={fix.link}>
                  <Link to={fix.link}>
                    <strong>{fix.title}</strong>
                    <span>{SHOT_NAMES[fix.shot_type]}</span>
                    <Icon name="right" />
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
      {number !== undefined && <ShotPlayer session={session} number={number} />}
    </section>
  )
}

/** Shows which shot to train, and leads to its history. */
function ByShot({ session }: { session: SessionDetail }) {
  return (
    <section className="card">
      <h2>Your shots</h2>
      <p className="soft">
        How often each measurement was in the good range, last time you played.
      </p>
      <ul className="by-shot">
        {shotTypesIn(session.shots).map(({ type }) => {
          const share = shareInRange(session.shots.filter((shot) => shot.type === type))
          return (
            share !== null && (
              <li key={type}>
                <Link to={`/history?type=${type}`}>
                  <strong>{SHOT_NAMES[type]}</strong>
                  <b>{formatShare(share)}</b>
                  <Icon name="right" />
                  <Meter share={share} />
                </Link>
              </li>
            )
          )
        })}
      </ul>
    </section>
  )
}

const STEPS = [
  { title: 'Film from the back', text: 'Behind the glass, in the middle, as high as you can.' },
  { title: 'Upload and say where you are', text: 'A training clip or a full match.' },
  { title: 'Work through the fixes', text: 'Most important first, each with a shot to look at.' },
]

function Welcome() {
  const client = useQueryClient()
  const load = useMutation({
    mutationFn: api.loadSamples,
    onSuccess: () => client.invalidateQueries(),
  })
  return (
    <div className="page">
      <section className="panel welcome">
        <CourtPicture />
        <div>
          <h1>See what to fix in your padel shots</h1>
          <p>
            Add a training clip or a full match filmed from the back of the court. You get every fix
            that matters, most important first, and can compare your form over time.
          </p>
          <div className="actions">
            <Link className="button light" to="/new">
              Add your first video
            </Link>
            <button
              type="button"
              className="button outline"
              onClick={() => load.mutate()}
              disabled={load.isPending}
            >
              Look around with sample data
            </button>
          </div>
          {load.error && <ErrorNote error={load.error} />}
        </div>
      </section>
      <ol className="how">
        {STEPS.map(({ title, text }) => (
          <li key={title} className="card">
            <strong>{title}</strong>
            <span>{text}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}
