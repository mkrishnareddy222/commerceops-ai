import type { FormEvent } from 'react'
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../context/AuthContext'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(email, password)
      const target = (location.state as { from?: string } | null)?.from ?? '/chat'
      navigate(target, { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to log in')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-screen">
      <form className="auth-card auth-form" onSubmit={handleSubmit} noValidate>
        {/* Logo */}
        <div className="auth-card-logo">
          <div className="auth-card-logo-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24">
              <path d="M12 3l7.5 4.3v8.4L12 20l-7.5-4.3V7.3L12 3zm0 2.3L6.5 8.5v6l5.5 3.2 5.5-3.2v-6L12 5.3zm-1 2.9h2v6h-2v-6z" fill="white" />
            </svg>
          </div>
          <span className="auth-card-logo-name">CommerceOps AI</span>
        </div>

        <h2>Welcome back</h2>
        <p className="auth-sub">Sign in to your workspace</p>

        {error && <div className="auth-error">{error}</div>}

        <div className="auth-field">
          <label htmlFor="login-email">Email address</label>
          <input
            id="login-email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@company.com"
            required
          />
        </div>

        <div className="auth-field">
          <label htmlFor="login-password">Password</label>
          <input
            id="login-password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••••"
            required
          />
        </div>

        <button className="auth-submit" type="submit" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>

        <p className="auth-toggle">
          Don't have an account? <Link to="/signup">Create one</Link>
        </p>
        <p className="auth-hint">
          Your API keys are encrypted on the server and never stored in the browser.
        </p>
      </form>
    </main>
  )
}
