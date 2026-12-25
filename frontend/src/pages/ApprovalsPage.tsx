import { useCallback, useEffect, useState } from 'react'

import { api } from '../api/client'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { useAuth } from '../context/AuthContext'
import type { ApprovalItem } from '../types'

function formatCents(cents: number | null): string {
  if (cents === null) return 'n/a'
  return `$${(cents / 100).toFixed(2)}`
}

function statusBadgeClass(status: string): string {
  if (status === 'approved') return 'badge badge-good'
  if (status === 'rejected') return 'badge badge-warn'
  return 'badge badge-neutral'
}

function ApprovalRow({
  item,
  onDecision,
  busy,
}: {
  item: ApprovalItem
  onDecision: (id: string, decision: 'approved' | 'rejected', reason: string) => void
  busy: boolean
}) {
  const [reason, setReason] = useState('')
  const [mode, setMode] = useState<'view' | 'approve' | 'reject'>('view')

  return (
    <li className="approval-row">
      <div className="approval-details">
        <strong>{item.action.replace(/_/g, ' ')}</strong>
        <span>
          {item.order_id ? `Order ${item.order_id}` : 'No order reference'} · refund{' '}
          {formatCents(item.refund_cents)}
        </span>
        <span>Requested by {item.requester_user_id}</span>
        <span>Created {item.created_at ? new Date(item.created_at).toLocaleString() : 'n/a'}</span>
        <span className={statusBadgeClass(item.status)}>{item.status}</span>
        {item.decided_by && (
          <span>
            Decided by {item.decided_by}
            {item.decided_at ? ` at ${new Date(item.decided_at).toLocaleString()}` : ''}
          </span>
        )}
        {item.decision_reason && <span>Reason: {item.decision_reason}</span>}
      </div>

      {item.status === 'pending' && (
        <div className="approval-actions">
          {mode === 'view' ? (
            <>
              <button
                type="button"
                className="primary-button"
                onClick={() => setMode('approve')}
              >
                Approve
              </button>
              <button
                type="button"
                className="danger-button"
                onClick={() => setMode('reject')}
              >
                Reject
              </button>
            </>
          ) : (
            <form
              className="decision-form"
              onSubmit={(event) => {
                event.preventDefault()
                onDecision(item.id, mode === 'approve' ? 'approved' : 'rejected', reason.trim())
                setMode('view')
              }}
            >
              <label htmlFor={`reason-${item.id}`}>Decision reason</label>
              <input
                id={`reason-${item.id}`}
                type="text"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                minLength={3}
                required
              />
              <button
                className="primary-button"
                type="submit"
                disabled={busy || reason.trim().length < 3}
              >
                Confirm {mode === 'approve' ? 'approval' : 'rejection'}
              </button>
              <button
                className="secondary-button"
                type="button"
                onClick={() => setMode('view')}
              >
                Cancel
              </button>
            </form>
          )}
        </div>
      )}
    </li>
  )
}

export function ApprovalsPage() {
  const { isApprover } = useAuth()
  const [queue, setQueue] = useState<ApprovalItem[]>([])
  const [mine, setMine] = useState<ApprovalItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const mineResponse = await api.listMyApprovals()
      setMine(mineResponse.items)
      if (isApprover) {
        const queueResponse = await api.listApprovalQueue()
        setQueue(queueResponse.items)
      } else {
        setQueue([])
      }
      setError('')
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : 'Unable to load approvals',
      )
    } finally {
      setLoading(false)
    }
  }, [isApprover])

  const reload = useCallback(async () => {
    setLoading(true)
    await load()
  }, [load])

  useEffect(() => {
    void load()
  }, [load])

  async function handleDecision(
    approvalId: string,
    decision: 'approved' | 'rejected',
    reason: string,
  ) {
    setBusy(true)
    setError('')
    try {
      await api.decideApproval(approvalId, decision, reason)
      await load()    } catch (decisionError) {
      setError(
        decisionError instanceof Error
          ? decisionError.message
          : 'Unable to record the decision',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="approvals-page" aria-label="Approvals">
      <div className="page-inner">
      <div className="page-heading">
        <h2>Approvals</h2>
        <p>
          Refund and sensitive operations pause here. Requesters cannot approve
          their own requests, and every decision records its approver, reason,
          and timestamp.
        </p>
      </div>

      {error && <ErrorState message={error} onRetry={() => void reload()} />}
      {loading ? <LoadingState label="Loading approval data..." /> : null}

      <div className="panel">
        <h3>My requests</h3>
        {!loading && mine.length === 0 ? (
          <EmptyState
            title="No submitted approvals"
            message="Refund requests you submit from chat will appear here with their live status."
          />
        ) : null}
        <ul className="approval-list">
          {mine.map((item) => (
            <ApprovalRow key={item.id} item={item} onDecision={handleDecision} busy={busy} />
          ))}
        </ul>
      </div>

      <div className="panel">
        <h3>Approval queue</h3>
        {!isApprover ? (
          <EmptyState
            title="Approver role required"
            message="Your account can submit requests but not review them. Approver or admin roles see the pending queue here."
          />
        ) : !loading && queue.length === 0 ? (
          <EmptyState
            title="Queue is empty"
            message="No pending approvals are waiting for review."
          />
        ) : null}
        {isApprover ? (
          <ul className="approval-list">
            {queue.map((item) => (
              <ApprovalRow key={item.id} item={item} onDecision={handleDecision} busy={busy} />
            ))}
          </ul>
        ) : null}
      </div>
      </div>
    </section>
  )
}
