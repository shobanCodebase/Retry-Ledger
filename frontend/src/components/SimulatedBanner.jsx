// Persistent, always-visible disclaimer per the honesty requirements.
// Text is a static UI label, not derived from backend data -- the
// backend's OWN "SIMULATED" note (from /metrics/comparison) is shown
// separately, verbatim, wherever metrics are displayed.
export default function SimulatedBanner() {
  return (
    <div className="w-full bg-amber-900/40 border-b border-amber-700 text-amber-200 text-xs font-medium tracking-wide py-1.5 px-4 text-center">
      SIMULATED — NOT REAL REVENUE
    </div>
  )
}