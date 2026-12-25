import type { FormEvent } from 'react'
import { useCallback, useEffect, useState } from 'react'

import { api } from '../api/client'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import type { ProviderCredential, ProviderInfo } from '../types'

export function ProvidersPage() {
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

  const load = useCallback(async () => {
    try {
      const [providerData, credentialData] = await Promise.all([
        api.listProviders(),
        api.listCredentials(),
      ])
      setProviders(providerData)
      setCredentials(credentialData)
      setError('')

      setProviderId((current) => {
        if (current && providerData.some((provider) => provider.id === current)) {
          return current
        }
        const preferred = providerData.find((provider) => provider.id === 'groq')
        const next = preferred ?? providerData[0]
        setModel((modelCurrent) => {
          if (modelCurrent && next?.models.includes(modelCurrent)) return modelCurrent
          return next?.models[0] ?? ''
        })
        return next?.id ?? ''
      })
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : 'Unable to load providers',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  const reload = useCallback(async () => {
    setLoading(true)
    await load()
  }, [load])

  useEffect(() => {
    void load()
  }, [load])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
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
          ? 'Credential saved and validated with the provider.'
          : 'Credential saved, but provider validation failed. Replace the key when ready.',
      )
      await load()
    } catch (saveError) {
      setFormError(
        saveError instanceof Error
          ? saveError.message
          : 'Unable to save provider credential',
      )
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(provider: string) {
    if (!window.confirm(`Remove the saved ${provider} credential?`)) return
    try {
      await api.deleteCredential(provider)
      await load()
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : 'Unable to delete credential',
      )
    }
  }

  const selectedProvider = providers.find((provider) => provider.id === providerId)

  return (
    <section className="providers-page" aria-label="Provider settings">
      <div className="page-heading">
        <h2>Provider settings</h2>
        <p>
          Choose your own provider, model, and API key. Keys are submitted once
          over HTTPS, encrypted server-side, and never returned to the browser.
        </p>
      </div>

      {loading ? <LoadingState label="Loading providers and saved credentials..." /> : null}
      {error ? <ErrorState message={error} onRetry={() => void reload()} /> : null}

      {!loading && !error ? (
        <>
          <form className="panel provider-form" onSubmit={handleSubmit}>
            <h3>Save or replace a credential</h3>
            {formError && <p className="auth-error">{formError}</p>}
            {notice && <p className="form-notice">{notice}</p>}

            <div className="auth-field">
              <label htmlFor="provider-select">Provider</label>
              <select
                id="provider-select"
                value={providerId}
                onChange={(event) => {
                  const next = event.target.value
                  setProviderId(next)
                  const provider = providers.find((item) => item.id === next)
                  setModel(provider?.models[0] ?? '')
                }}
              >
                {providers.map((provider) => (
                  <option key={provider.id} value={provider.id}>
                    {provider.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="auth-field">
              <label htmlFor="provider-model">Model</label>
              <select
                id="provider-model"
                value={model}
                onChange={(event) => setModel(event.target.value)}
              >
                {(selectedProvider?.models ?? []).map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            </div>

            <div className="auth-field">
              <label htmlFor="provider-label">Label (optional)</label>
              <input
                id="provider-label"
                type="text"
                value={label}
                onChange={(event) => setLabel(event.target.value)}
                maxLength={100}
              />
            </div>

            <div className="auth-field">
              <label htmlFor="provider-key">API key</label>
              <input
                id="provider-key"
                type="password"
                value={apiKey}
                onChange={(event) => setApiKey(event.target.value)}
                placeholder="Enter personal API key"
                autoComplete="off"
                minLength={8}
                required
              />
              <small>
                Masked input. The key is validated with a harmless provider
                request and stored encrypted; it is never displayed again.
              </small>
            </div>

            <button
              className="primary-button"
              type="submit"
              disabled={saving || !apiKey.trim() || !model}
            >
              {saving ? 'Validating and saving...' : 'Save and validate'}
            </button>
          </form>

          <div className="panel">
            <h3>Saved credentials</h3>
            {credentials.length === 0 ? (
              <EmptyState
                title="No saved credentials"
                message="Save a personal provider key to enable provider-backed chat and specialist responses."
              />
            ) : (
              <ul className="credential-list">
                {credentials.map((credential) => (
                  <li key={credential.id} className="credential-row">
                    <div>
                      <strong>{credential.provider}</strong>
                      {credential.is_default && <span className="badge badge-good">default</span>}
                      <span className="muted">{credential.model}</span>
                      {credential.label ? <span className="muted">{credential.label}</span> : null}
                      <span
                        className={
                          credential.is_valid ? 'badge badge-good' : 'badge badge-warn'
                        }
                      >
                        {credential.is_valid ? 'validated' : 'validation failed'}
                      </span>
                    </div>
                    <button
                      type="button"
                      className="danger-button"
                      onClick={() => void handleDelete(credential.provider)}
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      ) : null}
    </section>
  )
}
