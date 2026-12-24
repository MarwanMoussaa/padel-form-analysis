import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { api } from '../api'
import { CourtPicture } from '../components/CourtPicture'
import { Icon } from '../components/Icon'
import { ErrorNote } from '../components/Notes'
import { useSessions } from '../queries'

const OPTIONS = [
  {
    to: '/new',
    icon: 'add',
    title: 'Analyse a video',
    text: 'Upload a training clip or a full match.',
  },
  {
    to: '/sessions',
    icon: 'film',
    title: 'Open your videos',
    text: 'See what to fix in each one.',
  },
  {
    to: '/history',
    icon: 'history',
    title: 'Follow your progress',
    text: 'See how each shot changes over time.',
  },
  {
    to: '/compare',
    icon: 'compare',
    title: 'Compare two shots',
    text: 'Put then and now side by side.',
  },
] as const

/** Says what the app does and leads into it. Results stay on their own pages. */
export function HomePage() {
  const { data: sessions, error, refetch } = useSessions()
  return (
    <div className="page home">
      <section className="panel welcome">
        <CourtPicture />
        <div>
          <h1>See what to fix in your padel shots</h1>
          <p>Film from the back of the court, and get the fixes that matter most.</p>
        </div>
      </section>
      <nav aria-labelledby="options">
        <h2 id="options">What would you like to do?</h2>
        <ul className="options">
          {OPTIONS.map(({ to, icon, title, text }) => (
            <li key={to}>
              <Link to={to}>
                <Icon name={icon} />
                <strong>{title}</strong>
                <span>{text}</span>
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {error && <ErrorNote error={error} retry={refetch} />}
      {sessions?.length === 0 && <TrySamples />}
    </div>
  )
}

function TrySamples() {
  const client = useQueryClient()
  const navigate = useNavigate()
  const load = useMutation({
    mutationFn: api.loadSamples,
    onSuccess: async () => {
      await client.invalidateQueries()
      await navigate('/sessions')
    },
  })
  return (
    <div className="try-samples">
      <p>No video yet?</p>
      <button
        type="button"
        className="quiet"
        onClick={() => load.mutate()}
        disabled={load.isPending}
      >
        Look around with sample data
      </button>
      {load.error && <ErrorNote error={load.error} />}
    </div>
  )
}
