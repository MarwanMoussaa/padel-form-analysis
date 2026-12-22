import type { ReactNode } from 'react'
import { Icon } from './Icon'

interface Props {
  /** What is being picked, for screen readers. */
  label: string
  /** The current choice, large, with a second line that may be cut short. */
  title: string
  text?: string
  value: string | number
  onChange: (value: string) => void
  /** The options. */
  children: ReactNode
}

/** A native list, for its familiar picker on phones, under a face that shows the choice clearly. */
export function PickCard({ label, title, text, value, onChange, children }: Props) {
  return (
    <div className="pick">
      <span aria-hidden="true">
        <strong>{title}</strong>
        {text && <span>{text}</span>}
      </span>
      <Icon name="down" />
      <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value)}>
        {children}
      </select>
    </div>
  )
}
