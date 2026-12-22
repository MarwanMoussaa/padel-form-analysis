import { Link, useParams } from 'react-router'
import { Icon } from '../components/Icon'
import { MeasureList } from '../components/MeasureList'
import { ErrorNote, Loading, SampleNote } from '../components/Notes'
import { ShotPlayer } from '../components/ShotPlayer'
import { formatClock, formatDay } from '../core/format'
import { MEASURES } from '../core/measures'
import { bestShot, SHOT_NAMES } from '../core/shots'
import type { SessionDetail, ShotSummary } from '../core/types'
import { useSession } from '../queries'
import { NotFoundPage } from './NotFoundPage'

export function ShotPage() {
  const { id, number } = useParams()
  const { data: session, error, refetch } = useSession(id)

  if (error) return <ErrorNote error={error} retry={refetch} />
  if (!session) return <Loading />
  const index = session.shots.findIndex((shot) => shot.number === Number(number))
  if (index < 0) return <NotFoundPage />
  return <ShotReport session={session} index={index} />
}

function ShotReport({ session, index }: { session: SessionDetail; index: number }) {
  const shot = session.shots[index]
  const name = SHOT_NAMES[shot.type]
  const fixes = session.fixes.filter((fix) => fix.shot_numbers.includes(shot.number))
  const inGroup = (group: 'body' | 'ball') =>
    shot.measurements.filter((m) => MEASURES[m.key].group === group)
  const best = bestShot(session.shots, shot.type)

  return (
    <div className="page">
      <header className="title">
        <Link className="back" to={`/sessions/${session.id}`}>
          <Icon name="left" />
          {session.title}
        </Link>
        <h1>
          {name}, shot {shot.number}
        </h1>
        <p>
          {formatClock(shot.contact_time_s)} into the video, {formatDay(session.recorded_on)}
          {shot.type_certainty === 'not_sure' && '. Not sure of the shot type'}
        </p>
        <nav className="neighbours" aria-label="Other shots">
          <Neighbour session={session} shot={session.shots[index - 1]} direction="Previous" />
          <Neighbour session={session} shot={session.shots[index + 1]} direction="Next" />
        </nav>
      </header>
      {session.is_sample && <SampleNote />}
      <div className="split report">
        <div className="sticky">
          <ShotPlayer session={session} number={shot.number} />
          <div className="actions">
            <Link
              className="button"
              to={`/compare?type=${shot.type}&b=${session.id}&bShot=${shot.number}`}
            >
              Compare with your past form
            </Link>
            {best && best.number !== shot.number && (
              <Link
                className="button plain"
                to={`/compare?type=${shot.type}&a=${session.id}&aShot=${best.number}&b=${session.id}&bShot=${shot.number}`}
              >
                Compare with your best {name.toLowerCase()} here
              </Link>
            )}
          </div>
        </div>
        <div>
          <section>
            <h2>What to fix in this shot</h2>
            {fixes.length === 0 && <p>Nothing that repeats in your other shots.</p>}
            <ol className="shot-fixes">
              {fixes.map((fix) => (
                <li key={fix.measure}>
                  <strong>
                    {fix.title}
                    {fix.certainty === 'not_sure' && <em className="tag">Not sure</em>}
                  </strong>
                  <p>{fix.how}</p>
                </li>
              ))}
            </ol>
          </section>
          <MeasureList title="Body" items={inGroup('body')} />
          <MeasureList title="Ball" items={inGroup('ball')} />
        </div>
      </div>
    </div>
  )
}

interface NeighbourProps {
  session: SessionDetail
  shot: ShotSummary | undefined
  direction: 'Previous' | 'Next'
}

function Neighbour({ session, shot, direction }: NeighbourProps) {
  if (!shot) return null
  return (
    <Link to={`/sessions/${session.id}/shots/${shot.number}`} preventScrollReset>
      {direction} shot
    </Link>
  )
}
