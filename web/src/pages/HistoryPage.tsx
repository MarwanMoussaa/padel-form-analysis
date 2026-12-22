import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Empty, ErrorNote, Loading, SampleNote } from '../components/Notes'
import { TrendChart } from '../components/TrendChart'
import { TypeChips } from '../components/TypeChips'
import { shareBySession } from '../core/compare'
import { formatDay, plural } from '../core/format'
import { formatValue, MEASURES } from '../core/measures'
import { SHOT_NAMES } from '../core/shots'
import type { History, ShotType } from '../core/types'
import { useHistory } from '../queries'

export function HistoryPage() {
  const [params, setParams] = useSearchParams()
  const chosen = (params.get('type') as ShotType | null) ?? undefined
  const { data: history, error, refetch, isPlaceholderData } = useHistory(chosen)

  if (error) return <ErrorNote error={error} retry={refetch} />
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
      <Headline history={history} />
      <TypeChips
        types={history.shot_types.map((entry) => entry.type)}
        value={history.shot_type!}
        onChange={(type) => setParams({ type }, { replace: true, preventScrollReset: true })}
      />
      {history.is_sample && <SampleNote />}
      <div className={isPlaceholderData ? 'refreshing' : ''}>
        {history.sessions.length > 1 ? (
          <CompareDates key={history.shot_type} history={history} />
        ) : (
          <p>
            {history.sessions.length === 1
              ? 'Only one session has this shot so far. The trend starts with the next one.'
              : 'No session has this shot yet.'}
          </p>
        )}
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

/** Leads with the one number that sums up the change. */
function Headline({ history }: { history: History }) {
  const { sessions } = history
  const name = SHOT_NAMES[history.shot_type!].toLowerCase()
  const shares = shareBySession(history)
  const percent = (id: string) => {
    const share = shares.get(id)
    return share === undefined ? null : Math.round(share * 100)
  }
  const first = sessions[0] && percent(sessions[0].id)
  const last = sessions[0] && percent(sessions[sessions.length - 1].id)
  if (first == null || last == null || sessions.length < 2) {
    return (
      <header className="title">
        <h1>Your {name} over time</h1>
      </header>
    )
  }
  const trend = last > first ? 'is improving' : last < first ? 'has slipped' : 'is holding steady'
  return (
    <header className="title">
      <h1>
        Your {name} {trend}
      </h1>
      <p>
        {last}% of its measurements were in the good range on{' '}
        {formatDay(sessions[sessions.length - 1].recorded_on)}, compared with {first}% on{' '}
        {formatDay(sessions[0].recorded_on)}.
      </p>
    </header>
  )
}

function CompareDates({ history }: { history: History }) {
  const { sessions } = history
  const [then, setThen] = useState(sessions[0].id)
  const [now, setNow] = useState(sessions[sessions.length - 1].id)
  const options = sessions.map((session) => (
    <option key={session.id} value={session.id}>
      {formatDay(session.recorded_on)}, {session.title}
    </option>
  ))
  return (
    <section className="compare-dates" aria-label="Compare two sessions">
      <label>
        <span className="key then">Then</span>
        <select value={then} onChange={(event) => setThen(event.target.value)}>
          {options}
        </select>
      </label>
      <label>
        <span className="key now">Now</span>
        <select value={now} onChange={(event) => setNow(event.target.value)}>
          {options}
        </select>
      </label>
      <Link className="button" to={`/compare?type=${history.shot_type}&a=${then}&b=${now}`}>
        Compare side by side
      </Link>
    </section>
  )
}

function Numbers({ history }: { history: History }) {
  const { sessions, measures } = history
  return (
    <details>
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
