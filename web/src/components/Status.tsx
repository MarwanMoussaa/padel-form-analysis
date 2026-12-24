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
    <span className={`tag ${status}`}>
      <Icon name={icon} />
      {name}
    </span>
  )
}

/** The same without its words, for a row that says them once it is opened. */
export function StatusMark({ status }: { status: RangeStatus }) {
  if (status === 'no_target') return <span className="mark-only" />
  const { icon, name } = STATUS[status]
  return (
    <span className={`mark-only ${status}`} title={name}>
      <Icon name={icon} />
      <span className="hidden">{name}</span>
    </span>
  )
}
