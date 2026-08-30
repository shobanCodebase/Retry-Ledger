import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client.js'

function CIBar({ label, mean, ciLower, ciUpper, color }) {
  // Pure presentation: renders the ALREADY-COMPUTED mean/CI bounds from
  // the API as a horizontal bar. No calculation beyond scaling for display.
  const max = Math.max(ciUpper, 1)
  const pct = (v) => `${Math.max(0, Math.min(100, (v / max) * 100))}%`
  return (
    <div className="mb-3">
      <div className="flex justify-between text-xs mb-1">
        <span className="text-slate-300">{label}</span>
        <span className="font-mono text-slate-400">₹{mean.toFixed(2)} [₹{ciLower.toFixed(2)}, ₹{ciUpper.toFixed(2)}]</span>
      </div>
      <div className="relative h-3 bg-slate-900 rounded">
        <div className="absolute h-3 bg-slate-800 rounded" style={{ left: pct(ciLower), width: `calc(${pct(ciUpper)} - ${pct(ciLower)})` }} />
        <div className={`absolute w-0.5 h-3 ${color}`} style={{ left: pct(mean) }} />
      </div>
    </div>
  )
}

export default function Metrics() {
  const [status, setStatus] = useState('loading')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.getMetricsComparison()
      .then((d) => { setData(d); setStatus('success') })
      .catch((err) => { setError(err instanceof ApiError ? err : new ApiError(0, String(err))); setStatus('error') })
  }, [])

  if (status === 'loading') return <div className="text-slate-500 text-sm animate-pulse max-w-5xl mx-auto">Loading metrics…</div>

  if (status === 'error') {
    return (
      <div className="max-w-5xl mx-auto">
        <div className="border border-red-900 bg-red-950/40 rounded-lg p-4 text-sm">
          <div className="font-semibold text-red-400 mb-1">
            {error.status === 0 ? 'Backend unavailable' : error.status === 503 ? 'Evaluation artifacts unavailable' : `Request failed (HTTP ${error.status})`}
          </div>
          <div className="text-red-300 font-mono text-xs">{error.message}</div>
        </div>
      </div>
    )
  }

  const pv = data.policy_value
  const mq = data.model_quality
  const overlaps = pv.retry_ledger.ips.ci_lower <= pv.fixed_schedule_baseline.ips.ci_upper
    && pv.fixed_schedule_baseline.ips.ci_lower <= pv.retry_ledger.ips.ci_upper

  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <h1 className="text-lg font-semibold">Metrics & Comparison</h1>

      {/* Honesty / Failure Panel — first, most prominent */}
      <div className="border-2 border-amber-800 bg-amber-950/30 rounded-lg p-4">
        <h3 className="text-xs font-bold uppercase tracking-wide text-amber-300 mb-2">Honesty / Evaluation Limitations</h3>
        <ul className="text-sm text-amber-200 space-y-1.5 list-disc list-inside">
          <li className="font-semibold">SIMULATED — NOT REAL REVENUE</li>
          <li>{pv.note}</li>
          <li>Evaluation is based on {pv.n_test_rows} rows of logged bandit data (off-policy IPS/DR estimation), not live production traffic.</li>
          <li>
            Retry Ledger's and the baseline's 95% confidence intervals {overlaps ? 'substantially overlap' : 'do not overlap'} — current evidence
            is insufficient to establish statistically reliable superiority over the baseline. The Doubly Robust (DR) estimate reverses the
            point-estimate ranking versus IPS.
          </li>
          {mq._notes && Object.entries(mq._notes).map(([action, note]) => (
            <li key={action}><span className="font-mono">{action}</span>: {note}</li>
          ))}
        </ul>
      </div>

      {/* Policy Value */}
      <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-3">Policy Value (IPS / Doubly Robust, simulated)</h3>

        <div className="mb-4">
          <div className="text-xs text-slate-500 mb-2">IPS estimate — 95% bootstrap CI</div>
          <CIBar label="Retry Ledger" mean={pv.retry_ledger.ips.mean} ciLower={pv.retry_ledger.ips.ci_lower} ciUpper={pv.retry_ledger.ips.ci_upper} color="bg-sky-400" />
          <CIBar label="Fixed-schedule baseline" mean={pv.fixed_schedule_baseline.ips.mean} ciLower={pv.fixed_schedule_baseline.ips.ci_lower} ciUpper={pv.fixed_schedule_baseline.ips.ci_upper} color="bg-slate-400" />
        </div>

        <div className="mb-2">
          <div className="text-xs text-slate-500 mb-2">DR estimate — 95% bootstrap CI</div>
          <CIBar label="Retry Ledger" mean={pv.retry_ledger.dr.mean} ciLower={pv.retry_ledger.dr.ci_lower} ciUpper={pv.retry_ledger.dr.ci_upper} color="bg-sky-400" />
          <CIBar label="Fixed-schedule baseline" mean={pv.fixed_schedule_baseline.dr.mean} ciLower={pv.fixed_schedule_baseline.dr.ci_lower} ciUpper={pv.fixed_schedule_baseline.dr.ci_upper} color="bg-slate-400" />
        </div>

        <table className="w-full text-xs mt-4">
          <thead>
            <tr className="text-left text-slate-500 border-b border-slate-800">
              <th className="py-1 pr-3">Policy</th><th className="py-1 pr-3">IPS mean</th><th className="py-1 pr-3">IPS CI</th>
              <th className="py-1 pr-3">DR mean</th><th className="py-1 pr-3">DR CI</th><th className="py-1 pr-3">Valid propensity rows</th>
            </tr>
          </thead>
          <tbody>
            {[['Retry Ledger', pv.retry_ledger], ['Fixed-schedule baseline', pv.fixed_schedule_baseline]].map(([label, p]) => (
              <tr key={label} className="border-b border-slate-900">
                <td className="py-1.5 pr-3 font-mono">{label}</td>
                <td className="py-1.5 pr-3 font-mono">₹{p.ips.mean.toFixed(2)}</td>
                <td className="py-1.5 pr-3 font-mono">[₹{p.ips.ci_lower.toFixed(2)}, ₹{p.ips.ci_upper.toFixed(2)}]</td>
                <td className="py-1.5 pr-3 font-mono">₹{p.dr.mean.toFixed(2)}</td>
                <td className="py-1.5 pr-3 font-mono">[₹{p.dr.ci_lower.toFixed(2)}, ₹{p.dr.ci_upper.toFixed(2)}]</td>
                <td className="py-1.5 pr-3 font-mono">{p.n_valid_propensity_rows}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Model Quality — visually separated */}
      <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-3">Model Quality (per action)</h3>
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-slate-500 border-b border-slate-800">
              <th className="py-1 pr-3">Action</th><th className="py-1 pr-3">AUROC</th><th className="py-1 pr-3">PR-AUC</th>
              <th className="py-1 pr-3">Brier</th><th className="py-1 pr-3">n_train</th><th className="py-1 pr-3">n_val</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(mq).filter(([k]) => k !== '_notes').map(([action, m]) => (
              <tr key={action} className={`border-b border-slate-900 ${m.auroc !== null && m.auroc < 0.5 ? 'bg-amber-950/30' : ''}`}>
                <td className="py-1.5 pr-3 font-mono">{action}</td>
                <td className="py-1.5 pr-3 font-mono">{m.auroc?.toFixed(4) ?? '—'}</td>
                <td className="py-1.5 pr-3 font-mono">{m.pr_auc?.toFixed(4) ?? '—'}</td>
                <td className="py-1.5 pr-3 font-mono">{m.brier_score?.toFixed(4) ?? '—'}</td>
                <td className="py-1.5 pr-3 font-mono">{m.n_train ?? '—'}</td>
                <td className="py-1.5 pr-3 font-mono">{m.n_val ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {/* ECE not shown: not present in the API response -- not fabricated */}
      </div>
    </div>
  )
}