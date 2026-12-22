import { NavLink, Outlet, ScrollRestoration } from 'react-router'
import { Icon } from './components/Icon'

const LINKS = [
  { to: '/', label: 'Sessions', icon: 'sessions' },
  { to: '/history', label: 'History', icon: 'history' },
  { to: '/compare', label: 'Compare', icon: 'compare' },
  { to: '/new', label: 'New video', icon: 'add' },
] as const

export function Layout() {
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="top">
        <span className="brand">Padel Form</span>
        <nav aria-label="Main">
          {LINKS.map(({ to, label, icon }) => (
            <NavLink key={to} to={to} end={to === '/'}>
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
    </>
  )
}
