const statusStyle = {
  success: 'bg-emerald-900 text-emerald-300',
  escalated: 'bg-amber-900 text-amber-300',
  failure: 'bg-red-950 text-red-400',
}

export default function ExecutionResult({ execution }) {
  return (
    <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">4. Execution</h3>
      <div className="flex items-center gap-2 mb-2">
        <span className={`text-[10px] px-2 py-0.5 rounded ${statusStyle[execution.status] ?? 'bg-slate-800 text-slate-300'}`}>
          {execution.status.toUpperCase()}
        </span>
        <span className="text-xs text-slate-500 font-mono">{execution.execution_mode}</span>
        {!execution.external_api_called && (
          <span className="text-[10px] px-2 py-0.5 rounded bg-slate-800 text-slate-400">no external API called</span>
        )}
      </div>
      <div className="text-sm text-slate-300">{execution.message}</div>
      <div className="text-xs text-slate-500 mt-2 font-mono">idempotency_key: {execution.idempotency_key}</div>
    </div>
  )
}