export default function PolicyTrace({ policyTrace }) {
  return (
    <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">3. Policy Checks (Control)</h3>
        {policyTrace.was_overridden && (
          <span className="text-[10px] px-2 py-0.5 rounded bg-amber-900 text-amber-300">POLICY OVERRODE ML PREFERENCE</span>
        )}
      </div>
      <div className="space-y-3">
        {policyTrace.candidates.map((c, i) => (
          <div key={i} className={`rounded border p-2 ${c.allowed ? 'border-emerald-900 bg-emerald-950/30' : 'border-slate-800 bg-slate-950/50'}`}>
            <div className="flex items-center gap-2 text-sm mb-1">
              <span className="font-mono">{c.candidate_action}</span>
              <span className={`text-[10px] px-1.5 py-0.5 rounded ${c.allowed ? 'bg-emerald-900 text-emerald-300' : 'bg-red-950 text-red-400'}`}>
                {c.allowed ? 'PASS' : 'BLOCK'}
              </span>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-1 text-xs">
              {c.checks.map((chk, j) => (
                <div key={j} className={`px-2 py-1 rounded ${chk.allowed ? 'text-slate-400' : 'text-red-400 bg-red-950/40'}`}>
                  <span className="font-mono">{chk.rule}</span>: {chk.reason}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}