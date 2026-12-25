import type { FormEvent } from 'react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../api/client'
import { ErrorState } from '../components/States'
import { useAuth } from '../context/AuthContext'
import type { ChatResponse, ChatSource } from '../types'

const CONVERSATION_KEY = 'commerceops-conversation-id'

interface UiMessage {
  role: 'user' | 'assistant'
  content: string
  meta?: {
    route?: string
    intent?: string
    confidence?: number
    grounded?: boolean
    refused?: boolean
    approval_id?: string | null
    sources?: ChatSource[]
  }
}

const SUGGESTIONS = [
  'Find the status of order ORD-1001',
  'What is our return policy?',
  'What is the total sales revenue by product?',
  'What promotions is EverPeak running in outdoor apparel?',
  'Issue a $189.00 refund for order ORD-1003',
]

function createId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `conv-${Date.now()}`
}

export function ChatPage() {
  const { user: _user } = useAuth()
  const [conversationId] = useState(
    () => localStorage.getItem(CONVERSATION_KEY) ?? createId(),
  )
  const [messages, setMessages] = useState<UiMessage[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState('')
  const [lastPrompt, setLastPrompt] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    localStorage.setItem(CONVERSATION_KEY, conversationId)
  }, [conversationId])

  // Load history once on mount
  const loadHistory = useCallback(async () => {
    try {
      const history = await api.getHistory(conversationId)
      const filtered = history.messages.filter(
        (m) => m.role === 'user' || m.role === 'assistant',
      )
      setMessages(
        filtered.map((m) => ({
          role: m.role as 'user' | 'assistant',
          content: m.content,
        })),
      )
    } catch {
      // silent — history load failure doesn't block the user
    }
  }, [conversationId])

  useEffect(() => { void loadHistory() }, [loadHistory])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  // Auto-resize textarea
  function resize(el: HTMLTextAreaElement) {
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }

  const send = useCallback(
    async (prompt: string) => {
      setSending(true)
      setSendError('')
      setMessages((prev) => [...prev, { role: 'user', content: prompt }])
      setInput('')
      if (textareaRef.current) textareaRef.current.style.height = 'auto'

      try {
        const response: ChatResponse = await api.sendChat(conversationId, prompt)
        if (response.compacted) {
          setMessages([
            { role: 'assistant', content: 'Conversation compacted — earlier history was summarised.' },
          ])
        } else {
          setMessages((prev) => [
            ...prev,
            {
              role: 'assistant',
              content: response.content,
              meta: {
                route: response.route,
                intent: response.intent,
                confidence: response.confidence,
                grounded: response.grounded,
                refused: response.refused,
                approval_id: response.approval_id,
                sources: response.sources,
              },
            },
          ])
        }
      } catch (err) {
        setSendError(err instanceof Error ? err.message : 'The request failed.')
      } finally {
        setSending(false)
      }
    },
    [conversationId],
  )

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    const prompt = input.trim()
    if (!prompt || sending) return
    setLastPrompt(prompt)
    await send(prompt)
  }

  const workflowStatus = (() => {
    if (!messages.length) return 'idle'
    if (sending) return 'thinking…'
    const last = messages[messages.length - 1]
    if (last.role === 'assistant' && last.meta?.approval_id) return 'approval pending'
    return 'ready'
  })()

  return (
    <div className="chat-page">
      {/* ── Messages ── */}
      <div className="messages-wrap" aria-live="polite">
        <div className="messages-inner">
          {messages.length === 0 && !sending ? (
            <div className="chat-welcome">
              <div className="welcome-icon-wrap" aria-hidden="true">
                <svg viewBox="0 0 24 24">
                  <path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm-2 12H6v-2h12v2zm0-3H6V9h12v2zm0-3H6V6h12v2z" />
                </svg>
              </div>
              <h2>How can I help with operations?</h2>
              <p>Ask about orders, policies, analytics, market research, or submit a refund — routed through guardrails and specialist agents.</p>
            </div>
          ) : null}

          {messages.map((msg, i) => (
            <div
              className={`message ${msg.role}`}
              key={`${msg.role}-${i}`}
            >
              {msg.role === 'assistant' && (
                <div className="msg-avatar" aria-hidden="true">AI</div>
              )}
              <div>
                <div className="msg-bubble">{msg.content}</div>
                {msg.role === 'assistant' && msg.meta && (
                  <div className="msg-meta">
                    {msg.meta.route && msg.meta.route !== 'unknown' && (
                      <span className="route-badge">
                        <svg width="10" height="10" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path d="M10.894 2.553a1 1 0 00-1.788 0l-7 14a1 1 0 001.169 1.409l5-1.429A1 1 0 009 15.571V11a1 1 0 112 0v4.571a1 1 0 00.725.962l5 1.428a1 1 0 001.17-1.408l-7-14z" /></svg>
                        {msg.meta.route.replace(/_/g, ' ')} · {Math.round((msg.meta.confidence ?? 0) * 100)}%
                      </span>
                    )}
                    {msg.meta.grounded && (
                      <span className="badge badge-good">grounded</span>
                    )}
                    {msg.meta.refused && (
                      <span className="badge badge-warn">refused</span>
                    )}
                    {msg.meta.sources && msg.meta.sources.length > 0 && (
                      <span className="badge badge-neutral">{msg.meta.sources.length} source{msg.meta.sources.length > 1 ? 's' : ''}</span>
                    )}
                    {msg.meta.approval_id && (
                      <span className="badge badge-approval">
                        Approval pending ·{' '}
                        <Link to="/approvals">Review {msg.meta.approval_id.slice(0, 8)}</Link>
                      </span>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}

          {sending && (
            <div className="message assistant">
              <div className="msg-avatar" aria-hidden="true">AI</div>
              <div className="typing-indicator" aria-label="Thinking">
                <span /><span /><span />
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>
      </div>

      {/* ── Error ── */}
      {sendError && (
        <div style={{ padding: '0 20px 4px', maxWidth: 760, margin: '0 auto', width: '100%' }}>
          <ErrorState
            message={sendError}
            onRetry={lastPrompt ? () => void send(lastPrompt) : undefined}
          />
        </div>
      )}

      {/* ── Composer ── */}
      <div className="composer-row">
        <form className="composer" onSubmit={handleSubmit}>
          <textarea
            ref={textareaRef}
            aria-label="Chat message"
            value={input}
            rows={1}
            placeholder="Message CommerceOps AI…"
            onChange={(e) => {
              setInput(e.target.value)
              resize(e.target)
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                e.currentTarget.form?.requestSubmit()
              }
            }}
          />
          <button
            type="submit"
            className="send-btn"
            disabled={!input.trim() || sending}
            aria-label="Send message"
          >
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <path d="M10.894 2.553a1 1 0 00-1.788 0l-7 14a1 1 0 001.169 1.409l5-1.429A1 1 0 009 15.571V11a1 1 0 112 0v4.571a1 1 0 00.725.962l5 1.428a1 1 0 001.17-1.408l-7-14z" />
            </svg>
          </button>
        </form>
        <p style={{ textAlign: 'center', fontSize: '11px', color: 'var(--gray-400)', margin: '4px 0 0' }}>
          Status: {workflowStatus} · Enter to send, Shift+Enter for new line
        </p>
      </div>

      {/* ── Suggestions ── */}
      <div className="suggestions-row">
        <div className="suggestions-inner">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              className="suggestion-chip"
              onClick={() => setInput(s)}
              disabled={sending}
            >
              {s}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
