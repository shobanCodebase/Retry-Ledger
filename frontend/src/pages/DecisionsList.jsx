import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api/client.js'

const PAGE_SIZE = 20

const actionColor = {
  retry_now: 'text-sky-400', retry_after_6h: 'text-sky-400', retry_after_24h: 'text-sky-400',
  notify_customer: 'text-purple-400', escalate_human: 'text-amber-400',
}

export default function DecisionsList() {
  const navigate = useNavigate()
  const [status, setStatus] = useState('loading') // loading | success | error
  const [error, setError] = useState(null)
  const [data, setData] = useState(null)
  const [offset, setOffset] = useState(0)
  const [merchantFilter, setMerchantFilter] = useState('')
  const [actionFilter, setActionFilter] = useState('')

  useEffect(() => {
    let cancelled = false
    setStatus('loading')
    api
      .listDecisions({ limit: PAGE_SIZE, offset, merchant_id: merchantFilter || undefined, final_action: actionFilter || undefined })
      .then((d) => { if (!cancelled) { setData(d); setStatus('success') } })
      .catch((err) => { if (!cancelled) { setError(err instanceof ApiError ? err : new ApiError(0, String(err))); setStatus('error') } })
    return () => { cancelled = true }
  }, [offset, merchantFilter, actionFilter])

  const hasNext = data && offset + PAGE_SIZE < data.total
  const hasPrev = offset > 0

  return (
    <div className="max-w-6xl mx-auto space-y-4">
      <h1 className="text-lg font-semibold">Decisions</h1>

      <div className="flex gap-3 text-sm">
        <input
          placeholder="Filter by merchant_id"
          className="bg-slate-950 border border-slate-800 rounded px-2 py-1"
          value={merchantFilter}
          onChange={(e) => { setOffset(0); setMerchantFilter(e.target.value) }}
        />
        <select
          className="bg-slate-950 border border-slate-800 rounded px-2 py-1"
          value={actionFilter}
          onChange={(e) => { setOffset(0); setActionFilter(e.target.value) }}
        >
          <option value="">All final actions</option>
          <option value="retry_now">retry_now</option>
          <option value="retry_after_6h">retry_after_6h</option>
          <option value="retry_after_24h">retry_after_24h</option>
          <option value="notify_customer">notify_customer</option>
          <option value="escalate_human">escalate_human</option>
        </select>
      </div>

      {status === 'loading' && <div className="text-slate-500 text-sm animate-pulse">Loading decisions…</div>}

      {status === 'error' && (
        <div className="border border-red-900 bg-red-950/40 rounded-lg p-4 text-sm">
          <div className="font-semibold text-red-400 mb-1">
            {error.status === 0 ? 'Backend unavailable' : `Request failed (HTTP ${error.status})`}
          </div>
          <div className="text-red-300 font-mono text-xs">{error.message}</div>
        </div>
      )}

      {status === 'success' && data && data.decisions.length === 0 && (
        <div className="text-slate-500 text-sm border border-slate-800 rounded-lg p-6 text-center">
          No decisions found{merchantFilter || actionFilter ? ' for the current filters' : ''}.
        </div>
      )}

      {status === 'success' && data && data.decisions.length > 0 && (
        <>
          <div className="border border-slate-800 rounded-lg overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-500 text-xs border-b border-slate-800 bg-slate-900/50">
                  <th className="py-2 px-3">Payment ID</th>
                  <th className="py-2 px-3">Merchant</th>
                  <th className="py-2 px-3">Amount (₹)</th>
                  <th className="py-2 px-3">Cause</th>
                  <th className="py-2 px-3">ML Preferred</th>
                  <th className="py-2 px-3">Final Action</th>
                  <th className="py-2 px-3">Overridden</th>
                  <th className="py-2 px-3">Created</th>
                </tr>
              </thead>
              <tbody>
                {data.decisions.map((d) => (
                  <tr
                    key={d.id}
                    className="border-b border-slate-900 hover:bg-slate-900/60 cursor-pointer"
                    onClick={() => navigate(`/decisions/${encodeURIComponent(d.payment_id)}`)}
                  >
                    <td className="py-2 px-3 font-mono text-xs">{d.payment_id}</td>
                    <td className="py-2 px-3 font-mono text-xs">{d.merchant_id}</td>
                    <td className="py-2 px-3 font-mono">{d.amount_inr}</td>
                    <td className="py-2 px-3">
                      <div className="text-xs">{d.cause_category}</div>
                      <div className="text-[10px] text-slate-500">{d.cause_source} · {d.cause_confidence}</div>
                    </td>
                    <td className={`py-2 px-3 font-mono text-xs ${actionColor[d.ml_preferred_action] ?? ''}`}>{d.ml_preferred_action}</td>
                    <td className={`py-2 px-3 font-mono text-xs font-semibold ${actionColor[d.final_action] ?? ''}`}>{d.final_action}</td>
                    <td className="py-2 px-3">
                      {d.policy_trace?.was_overridden
                        ? <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-900 text-amber-300">OVERRIDDEN</span>
                        : <span className="text-[10px] text-slate-600">no</span>}
                    </td>
                    <td className="py-2 px-3 text-xs text-slate-500">{new Date(d.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between text-sm">
            <span className="text-slate-500 text-xs">
              Showing {offset + 1}–{Math.min(offset + PAGE_SIZE, data.total)} of {data.total}
            </span>
            <div className="flex gap-2">
              <button disabled={!hasPrev} onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))} className="text-xs px-2 py-1 rounded border border-slate-700 disabled:opacity-40 hover:bg-slate-800">
                Previous
              </button>
              <button disabled={!hasNext} onClick={() => setOffset((o) => o + PAGE_SIZE)} className="text-xs px-2 py-1 rounded border border-slate-700 disabled:opacity-40 hover:bg-slate-800">
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}