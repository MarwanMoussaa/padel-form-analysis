import { SHOT_NAMES } from '../core/shots'
import type { ShotType } from '../core/types'

interface Props {
  types: ShotType[]
  value: ShotType
  onChange: (type: ShotType) => void
}

export function TypeChips({ types, value, onChange }: Props) {
  return (
    <div className="chips" role="group" aria-label="Shot type">
      {types.map((type) => (
        <button
          key={type}
          type="button"
          aria-pressed={type === value}
          onClick={() => onChange(type)}
        >
          {SHOT_NAMES[type]}
        </button>
      ))}
    </div>
  )
}
