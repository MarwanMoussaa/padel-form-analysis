import type { Playback } from './usePlayback'
import { Icon } from './Icon'
import { Segmented } from './Segmented'

const SPEEDS = [
  { value: 0.25, label: '¼×', name: 'Quarter speed' },
  { value: 0.5, label: '½×', name: 'Half speed' },
  { value: 1, label: '1×', name: 'Full speed' },
]

export function describeMoment(t: number): string {
  if (Math.abs(t) < 0.017) return 'At contact'
  return `${Math.abs(t).toFixed(2)} s ${t < 0 ? 'before' : 'after'}`
}

export function PlaybackControls({ playback }: { playback: Playback }) {
  const { t, range, playing, rate, toggle, seek, setRate } = playback
  const [start, end] = range
  return (
    <div className="controls">
      <button
        type="button"
        className="round"
        onClick={toggle}
        aria-label={playing ? 'Pause' : 'Play'}
      >
        <Icon name={playing ? 'pause' : 'play'} />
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
        />
        <button
          type="button"
          className="contact-mark"
          style={{ left: `${(-start / (end - start)) * 100}%` }}
          onClick={() => seek(0)}
        >
          Contact
        </button>
      </div>
      <output className="moment">{describeMoment(t)}</output>
      <Segmented label="Speed" options={SPEEDS} value={rate} onChange={setRate} />
    </div>
  )
}
