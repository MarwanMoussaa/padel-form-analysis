import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Icon } from './Icon'

interface Props {
  title: string
  /** Where this page was opened from. */
  back?: { to: string; label: string }
  children?: ReactNode
  /** Sits beside the title. */
  actions?: ReactNode
}

export function PageHead({ title, back, children, actions }: Props) {
  return (
    <header className="head">
      <div>
        {back && (
          <Link className="back" to={back.to}>
            <Icon name="left" />
            {back.label}
          </Link>
        )}
        <h1>{title}</h1>
        {children && <p>{children}</p>}
      </div>
      {actions}
    </header>
  )
}
