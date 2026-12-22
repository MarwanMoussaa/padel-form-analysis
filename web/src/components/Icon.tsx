const PATHS = {
  play: 'M7 4.5v15l12-7.5z',
  pause: 'M7 5h3.5v14H7zM13.5 5H17v14h-3.5z',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  alert: 'M12 6v7M12 17v.5',
  question: 'M9 9.2a3 3 0 1 1 4.3 2.7c-.9.5-1.3 1-1.3 2M12 17.3v.4',
  sessions: 'M4 6h16M4 12h16M4 18h10',
  add: 'M12 5v14M5 12h14',
  compare: 'M4 5h6.5v14H4zM13.5 5H20v14h-6.5z',
  history: 'M4 18l5-6 4 3 7-9',
  left: 'M14.5 5.5L8 12l6.5 6.5',
  right: 'M9.5 5.5L16 12l-6.5 6.5',
  film: 'M4 7h11v10H4zM15 11l5-3v8l-5-3',
}

const FILLED = new Set<keyof typeof PATHS>(['play', 'pause'])

export function Icon({ name }: { name: keyof typeof PATHS }) {
  return (
    <svg
      className={FILLED.has(name) ? 'icon filled' : 'icon'}
      viewBox="0 0 24 24"
      aria-hidden="true"
    >
      <path d={PATHS[name]} />
    </svg>
  )
}
