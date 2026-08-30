import { useState } from 'react'
import { api, ApiError } from '../api/client.js'
import PerceptionResult from '../components/PerceptionResult.jsx'
import EVTable from '../components/EVTable.jsx'
import PolicyTrace from '../components/PolicyTrace.jsx'
import ExecutionResult from '../components/ExecutionResult.jsx'

const SCENARIOS = {
  scenario1: {
    payment_id: '', merchant_id: 'merchant_demo_1', method: 'upi',
    amount_inr: 8499.0, attempt_number: 1, decline_code: 'TEMP_RISK',
    decline_raw_message: 'ambiguous temporary/risk decline', is_recurring: false,
    e_mandate_afa_required: false, day_of_week: 'Friday', bank_holiday: false,
    customer_prior_success_rate: 0.92,
  },
  scenario2: {
    payment_id: '', merchant_id: 'merchant_demo_2', method: 'emandate',
    amount_inr: 52000.0, attempt_number: 3, decline_code: 'AFA_REQUIRED',
    decline_raw_message: 'AFA required for recurring e-mandate', is_recurring: true,
    e_mandate_afa_required: true, day_of_week: 'Friday', bank_holiday: false,
    customer_prior_success_rate: 0.6,
  },
}

function genId(prefix) {
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
}

export default function LiveDecision() {
  const [form, setForm] = useState({ ...SCENARIOS.scenario1 })
  const [status, setStatus] = useState('idle') // idle | loading | success | error
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  function loadScenario(key) {
    setForm({ ...SCENARIOS[key] })
    setResult(null)
    setStatus('idle')
    setError(null)
  }

  function updateField(field, value) {
    setForm((f) => ({ ...f, [field]: value }))
  }

  async function submit(e) {
    e.preventDefault()
    setStatus('loading')
    setError(null)
    setResult(null)
    try {
      const payload = {
        ...form,
        payment_id: form.payment_id || genId('pay_ui'),
        timestamp: new Date().toISOString(),
      }
      const data = await api.submitPaymentFailure(payload)
      setResult(data)
      setStatus('success')
    } catch (err) {
      setStatus('error')
      setError(err instanceof ApiError ? err : new ApiError(0, String(err)))
    }
  }

  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold">Live Decision View</h1>
        <div className="flex gap-2">
          <button onClick={() => loadScenario('scenario1')} className="text-xs px-2 py-1 rounded border border-slate-700 hover:bg-slate-800">
            Load Scenario 1 (low-risk)
          </button>
          <button onClick={() => loadScenario('scenario2')} className="text-xs px-2 py-1 rounded border border-slate-700 hover:bg-slate-800">
            Load Scenario 2 (AFA, ₹52,000)
          </button>
        </div>
      </div>

      <form onSubmit={submit} className="border border-slate-800 rounded-lg p-4 bg-slate-900/50 grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
        <label className="flex flex-col gap-1">
          <span className="text-xs text-slate-500">Merchant ID</span>
          <input className="bg-slate-950 border border-slate-800 rounded px-2 py-1" value={form.merchant_id} onChange={(e) => updateField('merchant_id', e.target.value)} required />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-slate-500">Method</span>
          <select className="bg-slate-950 border border-slate-800 rounded px-2 py-1" value={form.method} onChange={(e) => updateField('method', e.target.value)}>
            <option value="upi">upi</option>
            <option value="card">card</option>
            <option value="netbanking">netbanking</option>
            <option value="emandate">emandate</option>
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-slate-500">Amount (₹)</span>
          <input type="number" step="0.01" className="bg-slate-950 border border-slate-800 rounded px-2 py-1" value={form.amount_inr} onChange={(e) => updateField('amount_inr', parseFloat(e.target.value))} required />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-slate-500">Attempt #</span>
          <input type="number" min="1" className="bg-slate-950 border border-slate-800 rounded px-2 py-1" value={form.attempt_number} onChange={(e) => updateField('attempt_number', parseInt(e.target.value, 10))} required />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-slate-500">Decline Code</span>
          <select className="bg-slate-950 border border-slate-800 rounded px-2 py-1" value={form.decline_code} onChange={(e) => updateField('decline_code', e.target.value)}>
            <option value="TEMP_RISK">TEMP_RISK</option>
            <option value="INSUFF_FUNDS">INSUFF_FUNDS</option>
            <option value="BANK_DECLINE">BANK_DECLINE</option>
            <option value="CARD_EXPIRED">CARD_EXPIRED</option>
            <option value="AFA_REQUIRED">AFA_REQUIRED</option>
            <option value="BANK_TIMEOUT">BANK_TIMEOUT</option>
          </select>
        </label>
        <label className="flex flex-col gap-1 col-span-2">
          <span className="text-xs text-slate-500">Decline Message</span>
          <input className="bg-slate-950 border border-slate-800 rounded px-2 py-1" value={form.decline_raw_message} onChange={(e) => updateField('decline_raw_message', e.target.value)} />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-slate-500">Prior Success Rate</span>
          <input type="number" min="0" max="1" step="0.01" className="bg-slate-950 border border-slate-800 rounded px-2 py-1" value={form.customer_prior_success_rate} onChange={(e) => updateField('customer_prior_success_rate', parseFloat(e.target.value))} />
        </label>
        <label className="flex items-center gap-2 mt-4">
          <input type="checkbox" checked={form.is_recurring} onChange={(e) => updateField('is_recurring', e.target.checked)} />
          <span className="text-xs">Recurring</span>
        </label>
        <label className="flex items-center gap-2 mt-4">
          <input type="checkbox" checked={form.e_mandate_afa_required} onChange={(e) => updateField('e_mandate_afa_required', e.target.checked)} />
          <span className="text-xs">AFA Required</span>
        </label>
        <label className="flex items-center gap-2 mt-4">
          <input type="checkbox" checked={form.bank_holiday} onChange={(e) => updateField('bank_holiday', e.target.checked)} />
          <span className="text-xs">Bank Holiday</span>
        </label>
        <div className="col-span-2 md:col-span-4 flex justify-end">
          <button type="submit" disabled={status === 'loading'} className="px-4 py-1.5 rounded bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-sm font-medium">
            {status === 'loading' ? 'Submitting…' : 'Submit Payment Failure'}
          </button>
        </div>
      </form>

      {status === 'loading' && (
        <div className="text-slate-500 text-sm animate-pulse">Running pipeline: Perception → Decision → Policy → Execution…</div>
      )}

      {status === 'error' && error && (
        <div className="border border-red-900 bg-red-950/40 rounded-lg p-4 text-sm">
          <div className="font-semibold text-red-400 mb-1">
            {error.status === 0 ? 'Backend unavailable' : `Request failed (HTTP ${error.status})`}
          </div>
          <div className="text-red-300 font-mono text-xs">{error.message}</div>
        </div>
      )}

      {status === 'success' && result && (
        <div className="space-y-4">
          <PerceptionResult decision={result.decision} />
          <EVTable
            evTable={result.decision.ev_table}
            mlPreferredAction={result.decision.ml_preferred_action}
            finalAction={result.decision.final_action}
          />
          <PolicyTrace policyTrace={result.decision.policy_trace} />
          <ExecutionResult execution={result.execution} />
        </div>
      )}
    </div>
  )
}