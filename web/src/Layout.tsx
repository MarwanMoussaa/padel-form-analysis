import { Link, NavLink, Outlet, ScrollRestoration, useLocation } from 'react-router'
import { Icon } from './components/Icon'
import { Logo } from './components/Logo'

const LINKS = [
  { to: '/', label: 'Home', icon: 'home' },
  { to: '/history', label: 'History', icon: 'history' },
  { to: '/compare', label: 'Compare', icon: 'compare' },
  { to: '/new', label: 'Add video', icon: 'add' },
] as const

export function Layout() {
  const { pathname } = useLocation()
  // Reports and shots are opened from the home page, so it stays lit while reading them
  const inReport = pathname.startsWith('/sessions/')
  return (
    <div className="shell">
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="side">
        <Link className="brand" to="/" aria-label="Padel Form, home">
          <Logo />
          <span>Padel Form</span>
        </Link>
        <nav aria-label="Main">
          {LINKS.map(({ to, label, icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                [isActive || (to === '/' && inReport) ? 'active' : '', to === '/new' ? 'add' : '']
                  .join(' ')
                  .trim()
              }
            >
              <Icon name={icon} />
              {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  )
}
