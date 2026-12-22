import { useEffect, useRef, useState } from 'react'
import { formatDay, parseDay } from '../core/format'
import { axisFor, formatRange, formatValue, MEASURES } from '../core/measures'
import type { MeasureHistory } from '../core/types'

const HEIGHT = 168
const PAD = { top: 22, right: 16, bottom: 26, left: 16 }

/** One measurement over time: the average per session, with the good range shaded. */
export function TrendChart({ measure }: { measure: MeasureHistory }) {
  const { key, points } = measure
  const [width, setWidth] = useState(320)
  const [active, setActive] = useState<number | null>(null)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(box.current!)
    return () => observer.disconnect()
  }, [])

  const latest = points[points.length - 1]
  const { low, high } = latest
  const range = formatRange(key, low, high)
  const [min, max] = axisFor(key, [low, high, ...points.map((point) => point.average)])
  const days = points.map((point) => parseDay(point.recorded_on).getTime())
  const span = days[days.length - 1] - days[0]
  const x = (i: number) => {
    const share = span ? (days[i] - days[0]) / span : 0.5
    return PAD.left + share * (width - PAD.left - PAD.right)
  }
  const y = (value: number) =>
    PAD.top + ((max - value) / (max - min)) * (HEIGHT - PAD.top - PAD.bottom)
  const bandTop = high == null ? PAD.top : y(high)
  const bandBottom = low == null ? HEIGHT - PAD.bottom : y(low)
  const shown = active ?? points.length - 1
  const point = points[shown]
  // Keep the value clear of the line: below the point when the line comes down to it
  const lineAbove = [points[shown - 1], points[shown + 1]].some(
    (other) => other && y(other.average) < y(point.average) - 4,
  )
  const hasRoomBelow = y(point.average) + 26 < HEIGHT - PAD.bottom
  const valueY = y(point.average) + (lineAbove && hasRoomBelow ? 24 : -12)
  const anchor = (i: number) => {
    if (x(i) < 60) return 'start'
    return x(i) > width - 60 ? 'end' : 'middle'
  }

  return (
    <figure className="trend">
      <figcaption>
        <strong>{MEASURES[key].name}</strong>
        <span>{range ? `Good range ${range}` : 'No target'}</span>
      </figcaption>
      <div ref={box}>
        <svg
          width={width}
          height={HEIGHT}
          role="group"
          aria-label={`${MEASURES[key].name} by session`}
          onPointerMove={(event) => {
            const at = event.clientX - event.currentTarget.getBoundingClientRect().left
            const nearest = points.reduce(
              (best, _, i) => (Math.abs(x(i) - at) < Math.abs(x(best) - at) ? i : best),
              0,
            )
            setActive(nearest)
          }}
          onPointerLeave={() => setActive(null)}
        >
          {range && (
            <rect
              className="good-band"
              x={0}
              width={width}
              y={bandTop}
              height={bandBottom - bandTop}
              rx={4}
            />
          )}
          <line
            className="axis"
            x1={0}
            x2={width}
            y1={HEIGHT - PAD.bottom}
            y2={HEIGHT - PAD.bottom}
          />
          {active !== null && (
            <line
              className="crosshair"
              x1={x(active)}
              x2={x(active)}
              y1={PAD.top - 6}
              y2={HEIGHT - PAD.bottom}
            />
          )}
          <polyline points={points.map((p, i) => `${x(i)},${y(p.average)}`).join(' ')} />
          {points.map((p, i) => (
            <circle
              key={p.session_id}
              className={i === shown ? 'shown' : ''}
              cx={x(i)}
              cy={y(p.average)}
              r={i === shown ? 6 : 4}
              tabIndex={0}
              role="img"
              aria-label={`${formatDay(p.recorded_on)}: ${formatValue(key, p.average)}, average of ${p.shots}`}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
            />
          ))}
          <text className="value" x={x(shown)} y={valueY} textAnchor={anchor(shown)}>
            {formatValue(key, point.average)}
          </text>
          <text x={x(shown)} y={HEIGHT - 8} textAnchor={anchor(shown)}>
            {formatDay(point.recorded_on, 'short')}
            {point.in_range != null && `, ${point.in_range} of ${point.shots} in range`}
          </text>
        </svg>
      </div>
    </figure>
  )
}
