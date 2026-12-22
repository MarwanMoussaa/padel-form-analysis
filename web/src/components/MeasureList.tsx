import { formatRange, formatValue, MEASURES, rangeStatus } from '../core/measures'
import type { Measurement } from '../core/types'
import { RangeTrack } from './RangeTrack'
import { StatusTag } from './Status'

export function MeasureList({ title, items }: { title: string; items: Measurement[] }) {
  if (items.length === 0) return null
  return (
    <section>
      <h2>{title}</h2>
      <ul className="measures">
        {items.map((m) => {
          const range = formatRange(m.key, m.low, m.high)
          return (
            <li key={m.key}>
              <div className="measure-name">
                <strong>{MEASURES[m.key].name}</strong>
                <span>{MEASURES[m.key].help}</span>
              </div>
              <div className="measure-value">
                <b>{formatValue(m.key, m.value)}</b>
                <StatusTag status={rangeStatus(m)} />
              </div>
              {range && (
                <div className="measure-range">
                  <RangeTrack
                    measure={m.key}
                    low={m.low}
                    high={m.high}
                    marks={[{ value: m.value, tone: 'one' }]}
                  />
                  <span>Good range {range}</span>
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
