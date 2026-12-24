import { Fragment } from 'react'
import { Link, useParams } from 'react-router'
import { TryThis } from '../components/FixList'
import { Icon } from '../components/Icon'
import { MeasureList } from '../components/MeasureList'
import { ErrorPage, Loading, SampleNote } from '../components/Notes'
import { PageHead } from '../components/PageHead'
import { ShotPlayer } from '../components/ShotPlayer'
import { StatusTag } from '../components/Status'
import { formatClock, formatDay } from '../core/format'
import { MEASURES } from '../core/measures'
import { bestShot, countInRange, SHOT_NAMES } from '../core/shots'
import type { SessionDetail, ShotSummary } from '../core/types'
import { useSession } from '../queries'
import { NotFoundPage } from './NotFoundPage'

export function ShotPage() {
  const { id, number } = useParams()
  const { data: session, error, refetch } = useSession(id)

  if (error) return <ErrorPage error={error} retry={refetch} />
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
  const { good, all } = countInRange([shot])

  return (
    <div className="page">
      <PageHead
        title={`${name}, shot ${shot.number}`}
        back={{
          to: `/sessions/${session.id}?view=shots&shot=${shot.number}`,
          label: session.title,
        }}
        actions={
          <nav className="neighbours" aria-label="Other shots">
            <Neighbour session={session} shot={session.shots[index - 1]} direction="Previous" />
            <Neighbour session={session} shot={session.shots[index + 1]} direction="Next" />
          </nav>
        }
      >
        {formatClock(shot.contact_time_s)} into the video, {formatDay(session.recorded_on)}
        {shot.type_certainty === 'not_sure' && '. Not sure of the shot type'}
      </PageHead>
      {session.is_sample && <SampleNote />}
      <div className="report">
        <div className="report-left">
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
        <div className="report-right">
          <section className="card">
            <h2>What to fix in this shot</h2>
            {all > 0 && (
              <p className="soft">
                {good} of {all} measurements are in the good range.
              </p>
            )}
            {fixes.length === 0 && <p>Nothing that repeats in your other shots.</p>}
            <ol className="shot-fixes">
              {fixes.map((fix) => (
                <li key={fix.title}>
                  <strong>{fix.title}</strong>
                  {fix.certainty === 'not_sure' && <StatusTag status="not_sure" />}
                  <TryThis how={fix.how} />
                </li>
              ))}
            </ol>
          </section>
          {/* The key closes the lines that were opened for another shot */}
          <Fragment key={shot.number}>
            <MeasureList title="Body" items={inGroup('body')} />
            <MeasureList title="Ball" items={inGroup('ball')} />
          </Fragment>
          {shot.measurements.some((m) => m.low != null || m.high != null) && <RangeSource />}
        </div>
      </div>
    </div>
  )
}

/** The credit that the dataset's licence asks for. */
function RangeSource() {
  return (
    <p className="soft source">
      Good ranges were calculated from professional shots in{' '}
      <a href="https://doi.org/10.5281/zenodo.14653706" target="_blank" rel="noreferrer">
        PadelTracker100
      </a>{' '}
      by Bada-Nerín and others (
      <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">
        CC BY 4.0
      </a>
      ), and scaled to your height.
    </p>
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
    <Link
      className="button plain"
      to={`/sessions/${session.id}/shots/${shot.number}`}
      preventScrollReset
    >
      {direction === 'Previous' && <Icon name="left" />}
      {direction}
      <span className="hidden"> shot</span>
      {direction === 'Next' && <Icon name="right" />}
    </Link>
  )
}
