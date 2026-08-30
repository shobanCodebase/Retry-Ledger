export default function PerceptionResult({ decision }) {
  const sourceColor = decision.cause_source === 'deterministic' ? 'text-sky-400' : 'text-purple-400'
  return (
    <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/50">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">1. Perception</h3>
      <div className="grid grid-cols-3 gap-4 text-sm">
        <div>
          <div className="text-slate-500 text-xs">Cause Category</div>
          <div className="font-mono">{decision.cause_category}</div>
        </div>
        <div>
          <div className="text-slate-500 text-xs">Confidence</div>
          <div className="font-mono">{decision.cause_confidence}</div>
        </div>
        <div>
          <div className="text-slate-500 text-xs">Source</div>
          <div className={`font-mono ${sourceColor}`}>{decision.cause_source}</div>
        </div>
      </div>
    </div>
  )
}