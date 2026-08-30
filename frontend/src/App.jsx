import { Routes, Route, NavLink } from 'react-router-dom'
import SimulatedBanner from './components/SimulatedBanner.jsx'
import LiveDecision from './pages/LiveDecision.jsx'
import DecisionsList from './pages/DecisionsList.jsx'
import DecisionDetail from './pages/DecisionDetail.jsx'
import Metrics from './pages/Metrics.jsx'

const navItem =
  'px-3 py-2 text-sm rounded border border-transparent hover:border-slate-700 hover:bg-slate-900'
const navItemActive = 'border-slate-700 bg-slate-900 text-white'

export default function App() {
  return (
    <div className="min-h-screen flex flex-col">
      <SimulatedBanner />
      <header className="border-b border-slate-800 bg-slate-950 px-4 py-3 flex items-center gap-4">
        <span className="font-semibold tracking-tight">Retry Ledger</span>
        <nav className="flex gap-1 text-slate-300">
          <NavLink to="/" end className={({isActive}) => `${navItem} ${isActive ? navItemActive : ''}`}>Live Decision</NavLink>
          <NavLink to="/decisions" className={({isActive}) => `${navItem} ${isActive ? navItemActive : ''}`}>Decisions</NavLink>
          <NavLink to="/metrics" className={({isActive}) => `${navItem} ${isActive ? navItemActive : ''}`}>Metrics</NavLink>
        </nav>
      </header>
      <main className="flex-1 p-4">
        <Routes>
          <Route path="/" element={<LiveDecision />} />
          <Route path="/decisions" element={<DecisionsList />} />
          <Route path="/decisions/:paymentId" element={<DecisionDetail />} />
          <Route path="/metrics" element={<Metrics />} />
        </Routes>
      </main>
    </div>
  )
}