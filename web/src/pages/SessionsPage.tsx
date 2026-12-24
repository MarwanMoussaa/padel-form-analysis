import { Link } from 'react-router'
import { Icon } from '../components/Icon'
import { Empty, ErrorPage, Loading, SampleNote } from '../components/Notes'
import { PageHead } from '../components/PageHead'
import { formatDay, KIND_NAMES, plural } from '../core/format'
import type { SessionSummary } from '../core/types'
import { useSessions } from '../queries'

const STATUS_NAMES: Record<SessionSummary['status'], string> = {
  awaiting_video: 'Video missing',
  queued: 'Waiting for analysis',
  processing: 'Being analysed',
  ready: 'Ready',
  failed: 'Analysis failed',
}

export function SessionsPage() {
  const { data: sessions, error, refetch } = useSessions()

  if (error) return <ErrorPage error={error} retry={refetch} />
  if (!sessions) return <Loading />
  if (sessions.length === 0) {
    return (
      <Empty title="No videos yet">
        <p>Each video you add is kept here, with what to fix in it.</p>
        <Link className="button" to="/new">
          Add a video
        </Link>
      </Empty>
    )
  }

  return (
    <div className="page">
      <PageHead title="Your videos">Open one to see what to fix.</PageHead>
      {sessions.some((session) => session.is_sample) && <SampleNote />}
      <section className="card">
        <ul className="rows">
          {sessions.map((session) => (
            <li key={session.id}>
              <SessionRow session={session} />
            </li>
          ))}
        </ul>
      </section>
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
