import type { ShotSummary } from '../core/types'
import { SHOT_NAMES } from '../core/shots'

interface Props {
  shots: ShotSummary[]
  marked: number[]
}

/** The court from above, camera end at the bottom, with where each shot was hit. */
export function CourtPlan({ shots, marked }: Props) {
  return (
    <svg
      className="court-plan"
      viewBox="-0.4 -0.4 10.8 20.8"
      role="img"
      aria-label={`Where the ${shots.length} shots were hit, seen from above`}
    >
      <rect width="10" height="20" />
      <path d="M0 3.05H10M0 16.95H10M5 3.05V16.95" />
      <path className="net-line" d="M-0.3 10H10.3" />
      {shots.map((shot) => (
        <circle
          key={shot.number}
          className={marked.includes(shot.number) ? 'marked' : ''}
          cx={shot.court_x}
          cy={20 - shot.court_y}
          r="0.24"
        >
          <title>{`Shot ${shot.number}, ${SHOT_NAMES[shot.type]}`}</title>
        </circle>
      ))}
    </svg>
  )
}
