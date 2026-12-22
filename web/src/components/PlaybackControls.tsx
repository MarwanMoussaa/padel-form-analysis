import type { Playback } from './usePlayback'
import { Icon } from './Icon'

const SPEEDS = [
  { value: 0.25, label: '¼×' },
  { value: 0.5, label: '½×' },
  { value: 1, label: '1×' },
]
const STEP = 1 / 30

export function describeMoment(t: number): string {
  if (Math.abs(t) < 0.017) return 'At contact'
  return `${Math.abs(t).toFixed(2)} s ${t < 0 ? 'before' : 'after'}`
}

export function PlaybackControls({ playback }: { playback: Playback }) {
  const { t, range, playing, rate, toggle, seek, setRate } = playback
  const [start, end] = range
  const speed = SPEEDS.findIndex(({ value }) => value === rate)
  const place = (time: number) => `${((time - start) / (end - start)) * 100}%`
  return (
    <div className="controls">
      <button
        type="button"
        className="play"
        onClick={toggle}
        aria-label={playing ? 'Pause' : 'Play'}
      >
        <Icon name={playing ? 'pause' : 'play'} />
      </button>
      <button type="button" className="step" onClick={() => seek(t - STEP)} aria-label="Step back">
        <Icon name="back" />
      </button>
      <button
        type="button"
        className="step"
        onClick={() => seek(t + STEP)}
        aria-label="Step forward"
      >
        <Icon name="forward" />
      </button>
      <div className="scrub">
        <input
          type="range"
          aria-label="Moment in the shot"
          aria-valuetext={describeMoment(t)}
          min={start}
          max={end}
          step={1 / 60}
          value={t}
          onChange={(event) => seek(Number(event.target.value))}
          style={{ '--played': place(t) }}
        />
        <button
          type="button"
          className="contact-mark"
          style={{ left: place(0) }}
          onClick={() => seek(0)}
        >
          Contact
        </button>
      </div>
      <button
        type="button"
        className="speed"
        onClick={() => setRate(SPEEDS[(speed + 1) % SPEEDS.length].value)}
        aria-label={`${SPEEDS[speed].label} speed, change`}
        title="Change speed"
      >
        {SPEEDS[speed].label}
      </button>
    </div>
  )
}
