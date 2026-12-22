import { Link } from 'react-router'
import { Empty } from '../components/Notes'

export function NotFoundPage() {
  return (
    <Empty title="This page doesn't exist">
      <p>
        <Link to="/">Go to your sessions</Link>
      </p>
    </Empty>
  )
}
