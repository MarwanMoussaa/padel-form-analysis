import type { KeyboardEvent, PointerEvent } from 'react'
import { formatClock } from '../core/format'
import { SHOT_NAMES } from '../core/shots'
import type { ShotSummary } from '../core/types'

interface Props {
  shots: ShotSummary[]
  duration: number
  selected: number
  /** Shots to point out, such as those a fix is about. */
  marked: number[]
  onSelect: (number: number) => void
}

/**
 * Every shot on one line. It works as one control, where a click picks the nearest shot, because
 * a full match has hundreds of shots only a few pixels apart.
 */
export function Timeline({ shots, duration, selected, marked, onSelect }: Props) {
  const index = shots.findIndex((shot) => shot.number === selected)
  const shot = shots[index]
  const place = (time: number) => (time / duration) * 100

  function pickNearest(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect()
    const time = ((event.clientX - box.left) / box.width) * duration
    const nearest = shots.reduce((best, candidate) =>
      Math.abs(candidate.contact_time_s - time) < Math.abs(best.contact_time_s - time)
        ? candidate
        : best,
    )
    onSelect(nearest.number)
  }

  function step(event: KeyboardEvent) {
    const target = {
      ArrowRight: index + 1,
      ArrowUp: index + 1,
      ArrowLeft: index - 1,
      ArrowDown: index - 1,
      Home: 0,
      End: shots.length - 1,
    }[event.key]
    if (target === undefined) return
    event.preventDefault()
    if (shots[target]) onSelect(shots[target].number)
  }

  return (
    <div className="timeline">
      <div
        className="timeline-line"
        role="slider"
        tabIndex={0}
        aria-label="Shots in this video"
        aria-valuemin={1}
        aria-valuemax={shots.length}
        aria-valuenow={index + 1}
        aria-valuetext={`Shot ${shot.number}, ${SHOT_NAMES[shot.type]} at ${formatClock(shot.contact_time_s)}`}
        onPointerDown={pickNearest}
        onKeyDown={step}
      >
        {shots.map(({ number, contact_time_s }) => (
          <i
            key={number}
            className={`${marked.includes(number) ? 'marked' : ''} ${number === selected ? 'selected' : ''}`}
            style={{ left: `${place(contact_time_s)}%` }}
          />
        ))}
      </div>
      <div className="timeline-ends">
        <span>0:00</span>
        <span>{formatClock(duration)}</span>
      </div>
    </div>
  )
}
