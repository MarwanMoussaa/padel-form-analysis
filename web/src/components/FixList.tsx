import { plural } from '../core/format'
import { SHOT_NAMES } from '../core/shots'
import type { Fix, ShotSummary } from '../core/types'
import { Icon } from './Icon'

interface Props {
  fixes: Fix[]
  shots: ShotSummary[]
  selected: Fix | null
  onSelect: (fix: Fix) => void
  /** Shows a question mark in place of the rank. */
  unsure?: boolean
}

/** Every fix, most important first. The chosen one opens and drives the player beside the list. */
export function FixList({ fixes, shots, selected, onSelect, unsure }: Props) {
  const total = (fix: Fix) => shots.filter((shot) => shot.type === fix.shot_type).length
  return (
    <ol className={unsure ? 'fixes unsure' : 'fixes'}>
      {fixes.map((fix) => {
        const open = fix === selected
        return (
          <li key={`${fix.shot_type} ${fix.measure}`} className={open ? 'open' : ''}>
            <button type="button" aria-expanded={open} onClick={() => onSelect(fix)}>
              <strong>{fix.title}</strong>
              <span>
                {SHOT_NAMES[fix.shot_type]}, {fix.shot_numbers.length} of{' '}
                {plural(total(fix), 'shot')}
              </span>
              <Icon name="right" />
            </button>
            {open && (
              <div className="fix-detail">
                <p>{fix.why}</p>
                <p>
                  <b>Try this:</b> {fix.how}
                </p>
              </div>
            )}
          </li>
        )
      })}
    </ol>
  )
}
