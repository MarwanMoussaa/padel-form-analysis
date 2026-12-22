import { axisFor, formatRange, formatValue } from '../core/measures'
import type { MeasureKey } from '../core/types'

interface Props {
  measure: MeasureKey
  low?: number | null
  high?: number | null
  marks: { value: number; tone: 'one' | 'then' | 'now' }[]
}

/** A short scale with the good range shaded and a mark for each value. */
export function RangeTrack({ measure, low, high, marks }: Props) {
  const [start, end] = axisFor(measure, [low, high, ...marks.map((mark) => mark.value)])
  const place = (value: number) => ((value - start) / (end - start)) * 100
  const from = low == null ? 0 : place(low)
  const to = high == null ? 100 : place(high)
  const range = formatRange(measure, low, high)
  const values = marks.map((mark) => formatValue(measure, mark.value)).join(' and ')
  return (
    <div
      className="range-track"
      role="img"
      aria-label={range ? `${values}, good range ${range}` : values}
    >
      {range && <i className="good-range" style={{ left: `${from}%`, width: `${to - from}%` }} />}
      {marks.map((mark) => (
        <i
          key={mark.tone}
          className={`mark ${mark.tone}`}
          style={{ left: `${place(mark.value)}%` }}
        />
      ))}
    </div>
  )
}
