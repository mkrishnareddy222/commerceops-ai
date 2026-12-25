import type { FormEvent } from 'react'
import { useCallback, useEffect, useRef, useState } from 'react'

import { api } from '../api/client'
import { ErrorState, LoadingState } from './States'
import type { ProviderCredential, ProviderInfo } from '../types'

interface Props {
  onClose: () => void
}

export function ProvidersOverlay({ onClose }: Props) {
  const [providers, setProviders] = useState<ProviderInfo[]>([])
  const [credentials, setCredentials] = useState<ProviderCredential[]>([])
  const [providerId, setProviderId] = useState('')
  const [model, setModel] = useState('')
  const [label, setLabel] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState('')
  const panelRef = useRef<HTMLDivElement>(null)

  // Close on Escape
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  // Trap focus inside panel
  useEffect(() => {
    panelRef.current?.focus()
  }, [])

  const load = useCallback(async () => {
    try {
      const [providerData, credentialData] = await Promise.all([
        api.listProviders(),
        api.listCredentials(),
      ])
      setProviders(providerData)
      setCredentials(credentialData)
      setError('')

      setProviderId((cur) => {
        if (cur && providerData.some((p) => p.id === cur)) return cur
        const pref = providerData.find((p) => p.id === 'groq') ?? providerData[0]
        setModel(pref?.models[0] ?? '')
        return pref?.id ?? ''
      })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Unable to load providers')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setFormError('')
    setNotice('')
    setSaving(true)
    try {
      const saved = await api.saveCredential({
        provider: providerId,
        model,
        api_key: apiKey,
        label,
        is_default: true,
      })
      setApiKey('')
      setLabel('')
      setNotice(
        saved.is_valid
          ? 'Saved and validated successfully.'
          : 'Saved — but provider validation failed. Replace the key when ready.',
      )
      await load()
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to save credential')
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(provider: string) {
    if (!window.confirm(`Remove the saved ${provider} credential?`)) return
    try {
      await api.deleteCredential(provider)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete credential')
    }
  }

  const selectedProvider = providers.find((p) => p.id === providerId)

  return (
    <div
      className="overlay-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label="Provider settings"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
    >
      <div
        className="slide-panel"
        ref={panelRef}
        tabIndex={-1}
      >
        {/* Header */}
        <div className="slide-panel-header">
          <div>
            <h2>Provider settings</h2>
            <p>Your API key is encrypted server-side and never shown again.</p>
          </div>
          <button
            type="button"
            className="slide-close"
            onClick={onClose}
            aria-label="Close provider settings"
          >
            ✕
          </button>
        </div>

        {/* Body */}
        <div className="slide-panel-body">
          {loading && <LoadingState label="Loading providers…" />}
          {error && <ErrorState message={error} onRetry={() => void load()} />}

          {!loading && !error && (
            <>
              {/* Add / replace credential form */}
              <div className="provider-form-card">
                <h3>Add or replace a credential</h3>
                {formError && <p className="auth-error">{formError}</p>}
                {notice  && <p className="form-notice">{notice}</p>}

                <form onSubmit={handleSubmit}>
                  <div className="auth-field">
                    <label htmlFor="op-provider">Provider</label>
                    <select
                      id="op-provider"
                      value={providerId}
                      onChange={(e) => {
                        const next = e.target.value
                        setProviderId(next)
                        const prov = providers.find((p) => p.id === next)
                        setModel(prov?.models[0] ?? '')
                      }}
                    >
                      {providers.map((p) => (
                        <option key={p.id} value={p.id}>{p.name}</option>
                      ))}
                    </select>
                  </div>

                  <div className="auth-field">
                    <label htmlFor="op-model">Model</label>
                    <select
                      id="op-model"
                      value={model}
                      onChange={(e) => setModel(e.target.value)}
                    >
                      {(selectedProvider?.models ?? []).map((m) => (
                        <option key={m} value={m}>{m}</option>
                      ))}
                    </select>
                  </div>

                  <div className="auth-field">
                    <label htmlFor="op-label">Label (optional)</label>
                    <input
                      id="op-label"
                      type="text"
                      value={label}
                      onChange={(e) => setLabel(e.target.value)}
                      maxLength={100}
                      placeholder="e.g. Personal Groq key"
                    />
                  </div>

                  <div className="auth-field">
                    <label htmlFor="op-key">API key</label>
                    <input
                      id="op-key"
                      type="password"
                      value={apiKey}
                      onChange={(e) => setApiKey(e.target.value)}
                      placeholder="Paste key — masked and encrypted"
                      autoComplete="off"
                      minLength={8}
                      required
                    />
                    <small>Submitted once over HTTPS. Never stored in the browser.</small>
                  </div>

                  <button
                    className="btn btn-primary btn-lg"
                    type="submit"
                    disabled={saving || !apiKey.trim() || !model}
                    style={{ width: '100%' }}
                  >
                    {saving ? 'Validating…' : 'Save and validate'}
                  </button>
                </form>
              </div>

              {/* Saved credentials */}
              {credentials.length > 0 && (
                <div>
                  <h3 style={{ margin: '0 0 10px', fontSize: '14px', fontWeight: 600, color: 'var(--gray-700)' }}>
                    Saved credentials
                  </h3>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {credentials.map((cred) => (
                      <div key={cred.id} className="credential-item">
                        <div className="credential-info">
                          <span className="credential-name">{cred.provider}</span>
                          <div className="credential-meta">
                            <span className="credential-model">{cred.model}</span>
                            {cred.label && <span className="credential-model">· {cred.label}</span>}
                            {cred.is_default && <span className="badge badge-good">default</span>}
                            <span className={cred.is_valid ? 'badge badge-good' : 'badge badge-warn'}>
                              {cred.is_valid ? 'valid' : 'invalid'}
                            </span>
                          </div>
                        </div>
                        <button
                          type="button"
                          className="btn btn-danger"
                          onClick={() => void handleDelete(cred.provider)}
                        >
                          Remove
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {credentials.length === 0 && (
                <p style={{ color: 'var(--gray-400)', fontSize: '13px', textAlign: 'center', margin: 0 }}>
                  No saved credentials yet. Add one above to enable specialist agents.
                </p>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
