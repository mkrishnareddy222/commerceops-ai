import type { FormEvent } from 'react'
import { useState } from 'react'

import { api } from '../api/client'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import type { MarketIntelligenceResponse } from '../types'

const SAMPLE_QUESTIONS = [
  'What promotions is EverPeak running in outdoor apparel?',
  'Summarize competitor trends for TrailForge in the footwear segment.',
  'What competitor pricing trends should we track?',
]

export function MarketPage() {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<MarketIntelligenceResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function run(prompt: string) {
    setLoading(true)
    setError('')
    try {
      setResult(await api.runMarketIntelligence(prompt))
    } catch (runError) {
      setError(
        runError instanceof Error
          ? runError.message
          : 'Market research request failed',
      )
    } finally {
      setLoading(false)
    }
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const prompt = question.trim()
    if (!prompt || loading) return
    await run(prompt)
  }

  return (
    <section className="market-page" aria-label="Market intelligence">
      <div className="page-inner">
      <div className="page-heading">
        <h2>Market intelligence</h2>
        <p>
          Research follows a plan, research, reflect, respond workflow and only
          cites approved market samples.
        </p>
      </div>

      <form className="question-form" onSubmit={handleSubmit}>
        <label htmlFor="market-question">Market question</label>
        <div className="question-row">
          <input
            id="market-question"
            className="question-input"
            type="text"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask about competitors, promotions, or segments"
            required
          />
          <button className="primary-button" type="submit" disabled={loading || !question.trim()}>
            Run research
          </button>
        </div>
      </form>

      <div className="chip-row">
        {SAMPLE_QUESTIONS.map((sample) => (
          <button key={sample} type="button" className="chip" onClick={() => setQuestion(sample)}>
            {sample}
          </button>
        ))}
      </div>

      {loading ? <LoadingState label="Running plan, research, reflect, respond workflow..." /> : null}
      {error ? (
        <ErrorState
          message={error}
          onRetry={question.trim() ? () => void run(question.trim()) : undefined}
        />
      ) : null}

      {result && !loading && !error ? (
        <div className="panel">
          <h3>Research result</h3>
          <p className={result.grounded ? 'badge badge-good' : 'badge badge-warn'}>
            {result.refused
              ? `refused: ${result.refusal_reason ?? 'outside approved scope'}`
              : result.grounded
                ? 'grounded in approved market samples'
                : 'no matching approved samples'}
          </p>

          <div className="stage-chips">
            {result.stages.map((stage) => (
              <span key={stage.stage} className="badge badge-neutral">
                {stage.stage}: {stage.status}
              </span>
            ))}
          </div>

          <h4>Research plan</h4>
          <ol className="plan-list">
            {result.research_plan.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>

          <h4>Findings</h4>
          {result.findings.length === 0 ? (
            <p className="muted">No approved market samples matched this question.</p>
          ) : (
            <ul className="finding-list">
              {result.findings.map((finding) => (
                <li key={`${finding.competitor}-${finding.market_segment}`}>
                  <strong>{finding.competitor}</strong>
                  <span>{finding.market_segment}</span>
                  <p>{finding.observation}</p>
                  <small>Source: {finding.source_label}</small>
                </li>
              ))}
            </ul>
          )}

          <h4>Sources</h4>
          <ul className="plain-list">
            {result.sources.length === 0 ? (
              <li>none</li>
            ) : (
              result.sources.map((source) => <li key={source}>{source}</li>)
            )}
          </ul>

          <h4>Uncertainties</h4>
          <ul className="plain-list">
            {result.uncertainties.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>

          <h4>Reflections and limitations</h4>
          <ul className="plain-list">
            {result.reflections.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>

          <details>
            <summary>Structured summary</summary>
            <pre className="result-block">{result.structured_summary}</pre>
          </details>
        </div>
      ) : null}

      {!result && !loading && !error ? (
        <EmptyState
          title="No research yet"
          message="Run a market question to see the plan, findings, sources, uncertainties, and limitations."
        />
      ) : null}
      </div>
    </section>
  )
}
