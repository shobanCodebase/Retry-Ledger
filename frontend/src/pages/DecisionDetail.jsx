import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { api, ApiError } from '../api/client.js'
import PerceptionResult from '../components/PerceptionResult.jsx'
import EVTable from '../components/EVTable.jsx'
import PolicyTrace from '../components/PolicyTrace.jsx'
import ExecutionResult from '../components/ExecutionResult.jsx'

export default function DecisionDetail() {
  const { paymentId } = useParams()
  const [status, setStatus] = useState('loading') // loading | success | error | notfound
  const [error, setError] = useState(null)
  const [data, setData] = useState(null)

  useEffect(() => {
    let cancelled = false
    setStatus('loading')
    api
      .getDecisionDetail(paymentId)
      .then((d) => { if (!cancelled) { setData(d); setStatus('success') } })
      .catch((err) => {
        if (cancelled) return
        const e = err instanceof ApiError ? err : new ApiError(0, String(err))
        setError(e)
        setStatus(e.status === 404 ? 'notfound' : 'error')
      })
    return () => { cancelled = true }
  }, [paymentId])

  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold font-mono">{paymentId}</h1>
        <Link to="/decisions" className="text-xs px-2 py-1 rounded border border-slate-700 hover:bg-slate-800">
          ← Back to Decisions
        </Link>
      </div>

      {status === 'loading' && <div className="text-slate-500 text-sm animate-pulse">Loading decision detail…</div>}

      {status === 'notfound' && (
        <div className="border border-slate-800 bg-slate-900/40 rounded-lg p-6 text-center text-slate-400 text-sm">
          No decision found for payment_id <span className="font-mono">{paymentId}</span>.
        </div>
      )}

      {status === 'error' && error && (
        <div className="border border-red-900 bg-red-950/40 rounded-lg p-4 text-sm">
          <div className="font-semibold text-red-400 mb-1">
            {error.status === 0 ? 'Backend unavailable' : `Request failed (HTTP ${error.status})`}
          </div>
          <div className="text-red-300 font-mono text-xs">{error.message}</div>
        </div>
      )}

      {status === 'success' && data && (
        <div className="space-y-4">
          <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">Payment Event</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
              <div><div className="text-slate-500 text-xs">Merchant</div><div className="font-mono">{data.payment_event.merchant_id}</div></div>
              <div><div className="text-slate-500 text-xs">Method</div><div className="font-mono">{data.payment_event.method}</div></div>
              <div><div className="text-slate-500 text-xs">Amount</div><div className="font-mono">₹{data.payment_event.amount_inr}</div></div>
              <div><div className="text-slate-500 text-xs">Attempt #</div><div className="font-mono">{data.payment_event.attempt_number}</div></div>
              <div><div className="text-slate-500 text-xs">Decline Code</div><div className="font-mono">{data.payment_event.decline_code}</div></div>
              <div><div className="text-slate-500 text-xs">Recurring</div><div className="font-mono">{String(data.payment_event.is_recurring)}</div></div>
              <div><div className="text-slate-500 text-xs">AFA Required</div><div className="font-mono">{String(data.payment_event.e_mandate_afa_required)}</div></div>
              <div><div className="text-slate-500 text-xs">Timestamp</div><div className="font-mono text-xs">{new Date(data.payment_event.timestamp).toLocaleString()}</div></div>
            </div>
            <div className="mt-2 text-xs text-slate-500">Message: {data.payment_event.decline_raw_message}</div>
          </div>

          <PerceptionResult decision={data.decision} />
          <EVTable evTable={data.decision.ev_table} mlPreferredAction={data.decision.ml_preferred_action} finalAction={data.decision.final_action} />
          <PolicyTrace policyTrace={data.decision.policy_trace} />

          {data.decision.outcome && (
            <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">Outcome</h3>
              <pre className="text-xs text-slate-300">{JSON.stringify(data.decision.outcome, null, 2)}</pre>
            </div>
          )}

          <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50 flex gap-6 text-xs text-slate-500">
            <div>model_version_id: <span className="font-mono text-slate-400">{String(data.decision.model_version_id)}</span></div>
            <div>policy_version_id: <span className="font-mono text-slate-400">{String(data.decision.policy_version_id)}</span></div>
          </div>

          <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">Audit Trail</h3>
            <div className="space-y-2">
              {data.audit_trail.map((a, i) => (
                <div key={i} className="flex items-start gap-3 text-xs border-l-2 border-slate-800 pl-3">
                  <span className="text-slate-500 whitespace-nowrap">{new Date(a.created_at).toLocaleTimeString()}</span>
                  <span className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">{a.event_type}</span>
                  <span className="text-slate-500">({a.actor})</span>
                  <span className="text-slate-400 font-mono">{JSON.stringify(a.payload)}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Execution result is available via audit_trail's "execution_completed" entry
              payload, not a separate top-level API field -- shown via ExecutionResult
              only when that audit entry exists, using its actual payload (no fabrication). */}
          {(() => {
            const execEntry = data.audit_trail.find((a) => a.event_type === 'execution_completed')
            return execEntry ? <ExecutionResult execution={execEntry.payload} /> : null
          })()}
        </div>
      )}
    </div>
  )
}