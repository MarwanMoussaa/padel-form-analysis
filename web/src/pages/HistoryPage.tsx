import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Empty, ErrorPage, Loading, SampleNote } from '../components/Notes'
import { PageHead } from '../components/PageHead'
import { PickCard } from '../components/PickCard'
import { TrendChart } from '../components/TrendChart'
import { TypeChips } from '../components/TypeChips'
import { shareBySession } from '../core/compare'
import { formatDay, formatShare, plural } from '../core/format'
import { formatValue, MEASURES } from '../core/measures'
import { SHOT_NAMES } from '../core/shots'
import type { History, ShotType } from '../core/types'
import { useHistory } from '../queries'

export function HistoryPage() {
  const [params, setParams] = useSearchParams()
  const chosen = (params.get('type') as ShotType | null) ?? undefined
  const { data: history, error, refetch, isPlaceholderData } = useHistory(chosen)

  if (error) return <ErrorPage error={error} retry={refetch} />
  if (!history) return <Loading />
  if (history.shot_types.length === 0) {
    return (
      <Empty title="Your history starts with your first report">
        <p>Once a video is analysed, you can follow each measurement from session to session.</p>
        <Link className="button" to="/new">
          Add a video
        </Link>
      </Empty>
    )
  }

  return (
    <div className="page">
      <PageHead title="Your form over time">
        Each number is the average of all your shots in one session.
      </PageHead>
      <TypeChips
        types={history.shot_types.map((entry) => entry.type)}
        value={history.shot_type!}
        onChange={(type) => setParams({ type }, { replace: true, preventScrollReset: true })}
      />
      {history.is_sample && <SampleNote />}
      <div className={isPlaceholderData ? 'history refreshing' : 'history'}>
        <div className="history-top">
          <Progress history={history} />
          {history.sessions.length > 1 && (
            <CompareDates key={history.shot_type} history={history} />
          )}
        </div>
        <section className="trends" aria-label="Measurements over time">
          {history.measures.map((measure) => (
            <TrendChart key={measure.key} measure={measure} />
          ))}
        </section>
        <Numbers history={history} />
      </div>
    </div>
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
            : '. The trend starts with your next session.'}
        </p>
      </div>
      {judged.length > 1 && (
        <ol className="bars" aria-label="Share in the good range by session">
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

function CompareDates({ history }: { history: History }) {
  const { sessions } = history
  const [then, setThen] = useState(sessions[0].id)
  const [now, setNow] = useState(sessions[sessions.length - 1].id)
  const pick = (label: 'Then' | 'Now', id: string, onChange: (id: string) => void) => {
    const session = sessions.find((candidate) => candidate.id === id)!
    return (
      <div>
        <span className={`key ${label.toLowerCase()}`}>{label}</span>
        <PickCard
          label={`${label}: session`}
          title={formatDay(session.recorded_on)}
          text={session.title}
          value={id}
          onChange={onChange}
        >
          {sessions.map(({ id, recorded_on, title }) => (
            <option key={id} value={id}>
              {formatDay(recorded_on)}, {title}
            </option>
          ))}
        </PickCard>
      </div>
    )
  }
  return (
    <section className="card compare-dates">
      <h2>See the difference</h2>
      {pick('Then', then, setThen)}
      {pick('Now', now, setNow)}
      <Link className="button" to={`/compare?type=${history.shot_type}&a=${then}&b=${now}`}>
        Compare side by side
      </Link>
    </section>
  )
}

function Numbers({ history }: { history: History }) {
  const { sessions, measures } = history
  return (
    <details className="card">
      <summary>See the numbers as a table</summary>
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
    </details>
  )
}
