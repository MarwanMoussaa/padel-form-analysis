import { formatRange, formatValue, MEASURES, rangeStatus } from '../core/measures'
import type { Measurement } from '../core/types'
import { Icon } from './Icon'
import { RangeTrack } from './RangeTrack'
import { StatusMark, StatusTag } from './Status'

/** One line per measurement. The ones out of range start open, and the rest explain on request. */
export function MeasureList({ title, items }: { title: string; items: Measurement[] }) {
  if (items.length === 0) return null
  return (
    <section className="card">
      <h2>{title}</h2>
      <ul className="lines">
        {items.map((m) => (
          <li key={m.key}>
            <Line measurement={m} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function Line({ measurement: m }: { measurement: Measurement }) {
  const status = rangeStatus(m)
  const range = formatRange(m.key, m.low, m.high)
  return (
    <details open={status === 'off'}>
      <summary>
        <StatusMark status={status} />
        <strong>{MEASURES[m.key].name}</strong>
        <b>{formatValue(m.key, m.value)}</b>
        <Icon name="down" />
      </summary>
      <p>{MEASURES[m.key].help}</p>
      {range && (
        <RangeTrack
          measure={m.key}
          low={m.low}
          high={m.high}
          marks={[{ value: m.value, tone: 'one' }]}
        />
      )}
      <div className="verdict">
        {range && <span>Good range {range}</span>}
        <StatusTag status={status} />
      </div>
    </details>
  )
}
