const PATHS = {
  play: 'M7 4.5v15l12-7.5z',
  pause: 'M7 5h3.5v14H7zM13.5 5H17v14h-3.5z',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  alert: 'M12 6v7M12 17v.5',
  question: 'M9 9.2a3 3 0 1 1 4.3 2.7c-.9.5-1.3 1-1.3 2M12 17.3v.4',
  home: 'M4 11l8-6.5L20 11v8.5h-5.5V14h-5v5.5H4z',
  add: 'M12 5v14M5 12h14',
  compare: 'M4 5h6.5v14H4zM13.5 5H20v14h-6.5z',
  history: 'M4 18l5-6 4 3 7-9',
  left: 'M14.5 5.5L8 12l6.5 6.5',
  right: 'M9.5 5.5L16 12l-6.5 6.5',
  down: 'M5.5 9.5L12 16l6.5-6.5',
  back: 'M17 6l-7 6 7 6zM7 6v12',
  forward: 'M7 6l7 6-7 6zM17 6v12',
  swap: 'M4 8.5h15M15 4.5l4 4-4 4M20 15.5H5M9 11.5l-4 4 4 4',
  zoomIn: 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5L20 20M10.5 8v5M8 10.5h5',
  zoomOut: 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5L20 20M8 10.5h5',
  film: 'M4 7h11v10H4zM15 11l5-3v8l-5-3',
}

const FILLED = new Set<string>(['play', 'pause'])

export type IconName = keyof typeof PATHS

export function Icon({ name }: { name: IconName }) {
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
