import { useState, type ReactNode } from 'react'
import { Icon } from './Icon'

interface Props {
  title: string
  /** Only counts at first. After that the reader decides. */
  startOpen?: boolean
  children: ReactNode
}

/** Something not everyone needs, one press away, so that a page starts short. */
export function Fold({ title, startOpen = false, children }: Props) {
  const [open] = useState(startOpen)
  return (
    <details className="card fold" open={open}>
      <summary>
        {title}
        <Icon name="down" />
      </summary>
      {children}
    </details>
  )
}
