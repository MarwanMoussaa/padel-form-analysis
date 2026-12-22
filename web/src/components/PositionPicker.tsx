import { useId } from 'react'
import { POSITION_NAMES } from '../core/format'
import type { PlayerPosition } from '../core/types'

const PLACES: PlayerPosition[] = ['far_left', 'far_right', 'near_left', 'near_right']

interface Props {
  value: PlayerPosition | null
  onChange: (position: PlayerPosition) => void
}

/** The court as the camera sees it: tap where you are when the video starts. */
export function PositionPicker({ value, onChange }: Props) {
  const name = useId()
  return (
    <fieldset className="position">
      <legend>Where are you when the video starts?</legend>
      <div className="position-court">
        {PLACES.map((place) => (
          <label key={place}>
            <input
              type="radio"
              name={name}
              required
              checked={value === place}
              onChange={() => onChange(place)}
            />
            <span>{POSITION_NAMES[place]}</span>
          </label>
        ))}
      </div>
      <p>The camera is at the bottom.</p>
      {value?.startsWith('far') && (
        <p className="hint">
          Far players look small on video, so you mostly get position and movement. For full form
          tips, film from your own end.
        </p>
      )}
    </fieldset>
  )
}
