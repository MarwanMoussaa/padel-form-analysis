import { useEffect, useRef } from 'react'
import { SHOT_NAMES } from '../core/shots'
import type { ShotType } from '../core/types'

interface Props {
  types: ShotType[]
  value: ShotType
  onChange: (type: ShotType) => void
}

/** One row that scrolls sideways when the shots don't fit. */
export function TypeChips({ types, value, onChange }: Props) {
  const row = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const chip = row.current!.querySelector<HTMLElement>('[aria-pressed=true]')
    if (chip) row.current!.scrollLeft = chip.offsetLeft - row.current!.clientWidth / 3
  }, [value])
  return (
    <div className="chips one-row" role="group" aria-label="Shot type" ref={row}>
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
