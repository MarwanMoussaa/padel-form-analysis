import { Link } from 'react-router'
import { Empty } from '../components/Notes'

export function NotFoundPage() {
  return (
    <Empty title="This page doesn't exist">
      <Link className="button" to="/">
        Go to the home page
      </Link>
    </Empty>
  )
}
