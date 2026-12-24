import { Link, useSearchParams } from 'react-router'
import { Fold } from '../components/Fold'
import { Empty, ErrorPage, Loading, SampleNote } from '../components/Notes'
import { PageHead } from '../components/PageHead'
import { TrendChart } from '../components/TrendChart'
import { TypeChips } from '../components/TypeChips'
import { shareBySession } from '../core/compare'
import { formatDay, formatShare, plural } from '../core/format'
import { formatValue, MEASURES } from '../core/measures'
import { SHOT_NAMES } from '../core/shots'
import type { History, MeasureHistory, ShotType } from '../core/types'
import { useHistory } from '../queries'

export function HistoryPage() {
  const [params, setParams] = useSearchParams()
  const chosen = (params.get('type') as ShotType | null) ?? undefined
  const { data: history, error, refetch, isPlaceholderData } = useHistory(chosen)

  if (error) return <ErrorPage error={error} retry={refetch} />
  if (!history) return <Loading />
  if (history.shot_types.length === 0) {
    return (
      <Empty title="Your progress starts with your first report">
        <p>Once a video is analysed, you can follow each shot from video to video.</p>
        <Link className="button" to="/new">
          Add a video
        </Link>
      </Empty>
    )
  }

  const judged = history.measures.filter(hasRange)
  const others = history.measures.filter((measure) => !hasRange(measure))
  return (
    <div className="page">
      <PageHead title="Your progress">
        Each number is the average of all your shots in one video.
      </PageHead>
      <TypeChips
        types={history.shot_types.map((entry) => entry.type)}
        value={history.shot_type!}
        onChange={(type) => setParams({ type }, { replace: true, preventScrollReset: true })}
      />
      {history.is_sample && <SampleNote />}
      <div className={isPlaceholderData ? 'history refreshing' : 'history'}>
        <Progress history={history} />
        <Trends measures={judged.length > 0 ? judged : others} />
        {judged.length > 0 && others.length > 0 && (
          <Fold key={history.shot_type} title={`${others.length} more, without a good range`}>
            <Trends measures={others} />
          </Fold>
        )}
        <Numbers history={history} />
      </div>
    </div>
  )
}

/** Whether the newest video was compared with a good range. */
function hasRange({ points }: MeasureHistory): boolean {
  const { low, high } = points[points.length - 1]
  return low != null || high != null
}

function Trends({ measures }: { measures: MeasureHistory[] }) {
  return (
    <section className="trends" aria-label="Measurements over time">
      {measures.map((measure) => (
        <TrendChart key={measure.key} measure={measure} />
      ))}
    </section>
  )
}

/** Older sessions than this only show in the table. */
const BARS = 8

/** Leads with the one number that sums up the change. */
function Progress({ history }: { history: History }) {
  const name = SHOT_NAMES[history.shot_type!].toLowerCase()
  const shares = shareBySession(history)
  const judged = history.sessions.flatMap((session) => {
    const share = shares.get(session.id)
    return share === undefined ? [] : [{ session, share }]
  })
  if (judged.length === 0) {
    return (
      <section className="panel progress">
        <div>
          <h2>Your {name} has no good range to compare with yet</h2>
        </div>
      </section>
    )
  }

  const first = judged[0]
  const last = judged[judged.length - 1]
  const [from, to] = [first, last].map(({ share }) => Math.round(share * 100))
  const trend = to > from ? 'is improving' : to < from ? 'has slipped' : 'is holding steady'
  return (
    <section className="panel progress">
      <div>
        <h2>
          Your {name} {judged.length > 1 ? trend : 'so far'}
        </h2>
        <p className="big">{to}%</p>
        <p>
          of its measurements were in the good range on {formatDay(last.session.recorded_on)}
          {judged.length > 1
            ? `, compared with ${from}% on ${formatDay(first.session.recorded_on)}.`
            : '. The trend starts with your next video.'}
        </p>
        {judged.length > 1 && (
          <Link className="button light" to={`/compare?type=${history.shot_type}`}>
            Compare then and now
          </Link>
        )}
      </div>
      {judged.length > 1 && (
        <ol className="bars" aria-label="Share in the good range by video">
          {judged.slice(-BARS).map(({ session, share }) => (
            <li key={session.id}>
              <Link to={`/sessions/${session.id}`} title={session.title}>
                <b>{formatShare(share)}</b>
                <i style={{ '--share': share }} />
                <span>{formatDay(session.recorded_on, 'short')}</span>
              </Link>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}

function Numbers({ history }: { history: History }) {
  const { sessions, measures } = history
  return (
    <Fold title="See the numbers as a table">
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Average</th>
              {sessions.map((session) => (
                <th key={session.id} scope="col">
                  {formatDay(session.recorded_on)}
                  <span>{plural(session.shots, 'shot')}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {measures.map(({ key, points }) => (
              <tr key={key}>
                <th scope="row">{MEASURES[key].name}</th>
                {sessions.map((session) => {
                  const point = points.find((candidate) => candidate.session_id === session.id)
                  return <td key={session.id}>{point ? formatValue(key, point.average) : '–'}</td>
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Fold>
  )
}
