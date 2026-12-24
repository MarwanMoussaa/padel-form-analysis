import { Link, NavLink, Outlet, ScrollRestoration, useLocation } from 'react-router'
import { Icon } from './components/Icon'
import { Logo } from './components/Logo'

const LINKS = [
  { to: '/', label: 'Home', icon: 'home' },
  { to: '/sessions', label: 'Videos', icon: 'film' },
  { to: '/history', label: 'Progress', icon: 'history' },
  { to: '/compare', label: 'Compare', icon: 'compare' },
  { to: '/new', label: 'Add video', icon: 'add' },
] as const

export function Layout() {
  // The welcome page offers the same places itself, so the menu would only repeat them
  const isHome = useLocation().pathname === '/'
  return (
    <div className={isHome ? 'shell at-home' : 'shell'}>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="side">
        <Link className="brand" to="/" aria-label="Padel Form, home">
          <Logo />
          <span>Padel Form</span>
        </Link>
        {!isHome && (
          <nav aria-label="Main">
            {LINKS.map(({ to, label, icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  [isActive ? 'active' : '', to === '/new' ? 'add' : ''].join(' ').trim()
                }
              >
                <Icon name={icon} />
                {label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  )
}
