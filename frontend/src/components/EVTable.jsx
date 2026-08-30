export default function EVTable({ evTable, mlPreferredAction, finalAction }) {
  // Display-only sort by EV descending -- no business decision made here,
  // matches the ordering the backend's own rank_actions() already produces.
  const rows = Object.entries(evTable)
    .sort(([, a], [, b]) => (b.ev ?? -Infinity) - (a.ev ?? -Infinity))
    .map(([action, v], i) => ({ action, ...v, rank: i + 1 }))

  return (
    <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">2. Decision / Expected Value Table</h3>
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-slate-500 text-xs border-b border-slate-800">
            <th className="py-1 pr-2">Rank</th>
            <th className="py-1 pr-2">Action</th>
            <th className="py-1 pr-2">P(success)</th>
            <th className="py-1 pr-2">Cost</th>
            <th className="py-1 pr-2">EV (₹)</th>
            <th className="py-1 pr-2">Model</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr
              key={r.action}
              className={`border-b border-slate-900 ${r.action === finalAction ? 'bg-emerald-950/40' : ''} ${r.action === mlPreferredAction ? 'ring-1 ring-inset ring-sky-800' : ''}`}
            >
              <td className="py-1.5 pr-2 text-slate-500">{r.rank}</td>
              <td className="py-1.5 pr-2 font-mono">
                {r.action}
                {r.action === mlPreferredAction && <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-sky-900 text-sky-300">ML PREFERRED</span>}
                {r.action === finalAction && <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-emerald-900 text-emerald-300">FINAL</span>}
              </td>
              <td className="py-1.5 pr-2 font-mono">{r.p_success ?? '—'}</td>
              <td className="py-1.5 pr-2 font-mono">{r.cost}</td>
              <td className="py-1.5 pr-2 font-mono">{r.ev ?? '—'}</td>
              <td className="py-1.5 pr-2">
                {r.model_available
                  ? <span className="text-emerald-400 text-xs">available</span>
                  : <span className="text-amber-400 text-xs" title={r.reason}>unavailable</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}