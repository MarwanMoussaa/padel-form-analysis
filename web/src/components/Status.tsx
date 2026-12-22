import type { RangeStatus } from '../core/measures'
import { Icon } from './Icon'

const STATUS = {
  good: { icon: 'check', name: 'In range' },
  off: { icon: 'alert', name: 'Out of range' },
  not_sure: { icon: 'question', name: 'Not sure' },
} as const

export function StatusTag({ status }: { status: RangeStatus }) {
  if (status === 'no_target') return null
  const { icon, name } = STATUS[status]
  return (
    <span className={`status ${status}`}>
      <Icon name={icon} />
      {name}
    </span>
  )
}
