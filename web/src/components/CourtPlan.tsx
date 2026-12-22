import type { ShotSummary } from '../core/types'
import { SHOT_NAMES } from '../core/shots'

interface Props {
  shots: ShotSummary[]
  marked: number[]
}

/** The court from above, camera end at the bottom, with where each shot was hit. */
export function CourtPlan({ shots, marked }: Props) {
  // Marked shots go last, so they are never hidden behind the others
  const drawn = [...shots].sort(
    (a, b) => Number(marked.includes(a.number)) - Number(marked.includes(b.number)),
  )
  return (
    <svg
      className="court-plan"
      viewBox="-0.6 -0.6 11.2 21.2"
      role="img"
      aria-label={`Where the ${shots.length} shots were hit, seen from above`}
    >
      <rect className="glass" x="-0.6" y="-0.6" width="11.2" height="21.2" rx="0.9" />
      <rect width="10" height="20" rx="0.3" />
      <path d="M0 3.05H10M0 16.95H10M5 3.05V16.95" />
      <path className="net-line" d="M-0.3 10H10.3" />
      {drawn.map((shot) => (
        <circle
          key={shot.number}
          className={marked.includes(shot.number) ? 'marked' : ''}
          cx={shot.court_x}
          cy={20 - shot.court_y}
          r={marked.includes(shot.number) ? 0.34 : 0.24}
        >
          <title>{`Shot ${shot.number}, ${SHOT_NAMES[shot.type]}`}</title>
        </circle>
      ))}
    </svg>
  )
}
