import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../api'
import { CourtPicture } from '../components/CourtPicture'
import { ErrorNote, Loading, SampleNote } from '../components/Notes'
import { ShotPlayer } from '../components/ShotPlayer'
import { formatDay, KIND_NAMES, plural } from '../core/format'
import { clearestExample, SHOT_NAMES } from '../core/shots'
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

  if (error) return <ErrorNote error={error} retry={refetch} />
  if (!sessions) return <Loading />
  if (sessions.length === 0) return <Welcome />

  return (
    <>
      {latest.data && <Latest session={latest.data} />}
      <section className="page">
        <div className="heading-row">
          <h2>All sessions</h2>
          <Link className="button" to="/new">
            Add a video
          </Link>
        </div>
        {sessions.some((session) => session.is_sample) && <SampleNote />}
        <ul className="rows">
          {sessions.map((session) => (
            <li key={session.id}>
              <Link to={`/sessions/${session.id}`}>
                <strong>{session.title}</strong>
                <span>
                  {formatDay(session.recorded_on)}, {KIND_NAMES[session.kind].toLowerCase()}
                </span>
                <span className="row-end">
                  {session.status === 'ready'
                    ? `${plural(session.shot_count, 'shot')}, ${plural(session.fix_count, 'fix', 'fixes')}`
                    : STATUS_NAMES[session.status]}
                  {session.is_sample && <em className="tag">Sample</em>}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}

function Latest({ session }: { session: SessionDetail }) {
  const fixes = session.fixes.filter((fix) => fix.certainty === 'sure').slice(0, 3)
  const number = fixes[0] ? clearestExample(fixes[0], session.shots) : session.shots[0]?.number
  return (
    <section className="band">
      <div className="split">
        <div>
          <h1>{fixes.length > 0 ? 'What to work on next' : 'Nothing to fix here'}</h1>
          <p>
            {session.title}, {formatDay(session.recorded_on)}
            {session.is_sample && ' (sample)'}
          </p>
          <ol className="next">
            {fixes.map((fix) => (
              <li key={`${fix.shot_type} ${fix.measure}`}>
                <strong>{fix.title}</strong>
                <span>{SHOT_NAMES[fix.shot_type]}</span>
              </li>
            ))}
          </ol>
          <Link className="button light" to={`/sessions/${session.id}`}>
            See the full report
          </Link>
        </div>
        {number !== undefined && <ShotPlayer session={session} number={number} />}
      </div>
    </section>
  )
}

function Welcome() {
  const client = useQueryClient()
  const load = useMutation({
    mutationFn: api.loadSamples,
    onSuccess: () => client.invalidateQueries(),
  })
  return (
    <section className="band welcome">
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
      <CourtPicture />
    </section>
  )
}
