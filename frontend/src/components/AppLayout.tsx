import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'

import { useAuth } from '../context/AuthContext'
import { ProvidersOverlay } from './ProvidersOverlay'

const NAV_ITEMS = [
  { to: '/chat',               label: 'Chat' },
  { to: '/approvals',          label: 'Approvals' },
  { to: '/analytics',          label: 'Analytics' },
  { to: '/market-intelligence', label: 'Market Intelligence' },
]

export function AppLayout() {
  const { user, logout } = useAuth()
  const [providerOpen, setProviderOpen] = useState(false)

  const initials = user?.display_name
    ?.split(' ')
    .map((w) => w[0])
    .join('')
    .slice(0, 2)
    .toUpperCase() ?? '?'

  return (
    <div className="app-frame">
      <a className="skip-link" href="#main-content">Skip to main content</a>

      {/* ── Header ── */}
      <header className="app-header">
        {/* Logo */}
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24">
              <path d="M12 3l7.5 4.3v8.4L12 20l-7.5-4.3V7.3L12 3zm0 2.3L6.5 8.5v6l5.5 3.2 5.5-3.2v-6L12 5.3zm-1 2.9h2v6h-2v-6z" />
            </svg>
          </div>
          <div>
            <div className="brand-name">CommerceOps AI</div>
            <div className="brand-sub">
              <span className="status-dot" />
              Governed agent workspace
            </div>
          </div>
        </div>

        {/* Nav */}
        <nav className="app-nav" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `nav-link${isActive ? ' nav-link-active' : ''}`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        {/* Right side */}
        <div className="header-right">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setProviderOpen(true)}
            aria-label="Open provider settings"
          >
            <svg width="14" height="14" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path fillRule="evenodd" d="M11.49 3.17c-.38-1.56-2.6-1.56-2.98 0a1.532 1.532 0 01-2.286.948c-1.372-.836-2.942.734-2.106 2.106.54.886.061 2.042-.947 2.287-1.561.379-1.561 2.6 0 2.978a1.532 1.532 0 01.947 2.287c-.836 1.372.734 2.942 2.106 2.106a1.532 1.532 0 012.287.947c.379 1.561 2.6 1.561 2.978 0a1.533 1.533 0 012.287-.947c1.372.836 2.942-.734 2.106-2.106a1.533 1.533 0 01.947-2.287c1.561-.379 1.561-2.6 0-2.978a1.532 1.532 0 01-.947-2.287c.836-1.372-.734-2.942-2.106-2.106a1.532 1.532 0 01-2.287-.947zM10 13a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
            </svg>
            Settings
          </button>

          <div className="user-chip">
            <div className="user-avatar" aria-hidden="true">{initials}</div>
            <span>{user?.display_name}</span>
            <span className="role-badge">{user?.role}</span>
          </div>

          <button
            type="button"
            className="logout-button"
            onClick={() => void logout()}
          >
            Sign out
          </button>
        </div>
      </header>

      {/* ── Page content ── */}
      <main id="main-content" className="page-content" tabIndex={-1}>
        <Outlet />
      </main>

      {/* ── Provider settings slide-over ── */}
      {providerOpen && (
        <ProvidersOverlay onClose={() => setProviderOpen(false)} />
      )}
    </div>
  )
}
