import { formatRange, formatValue, MEASURES, rangeStatus } from '../core/measures'
import type { Measurement } from '../core/types'
import { RangeTrack } from './RangeTrack'
import { StatusTag } from './Status'

export function MeasureList({ title, items }: { title: string; items: Measurement[] }) {
  if (items.length === 0) return null
  return (
    <section className="card">
      <h2>{title}</h2>
      <ul className="measures">
        {items.map((m) => {
          const range = formatRange(m.key, m.low, m.high)
          return (
            <li key={m.key}>
              <strong>{MEASURES[m.key].name}</strong>
              <b className="measure-value">{formatValue(m.key, m.value)}</b>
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
                <StatusTag status={rangeStatus(m)} />
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
