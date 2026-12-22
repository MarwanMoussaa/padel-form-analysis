/** The service line, the centre line and the ball. The same drawing as public/icon.svg. */
export function Logo() {
  return (
    <svg className="logo" viewBox="0 0 34 34" aria-hidden="true">
      <rect className="floor" width="34" height="34" rx="10" />
      <path className="lines" d="M0 21h34M17 21v13" />
      <circle className="dot" cx="22.5" cy="11" r="5" />
    </svg>
  )
}
