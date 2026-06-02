import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAccount } from '../contexts/AccountContext'
import StatusDot from '../components/StatusDot'

const API = 'http://localhost:8765'

// ── helpers ───────────────────────────────────────────────────────────────────

function fmt(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('en-PH', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

// ── Stat card ─────────────────────────────────────────────────────────────────

function StatCard({ label, value, color = 'text-white', sub }) {
  return (
    <div className="bg-gray-800 rounded-xl p-4 space-y-1">
      <p className="text-xs text-gray-400">{label}</p>
      <p className={`text-3xl font-bold ${color}`}>{value ?? '–'}</p>
      {sub && <p className="text-[10px] text-gray-600">{sub}</p>}
    </div>
  )
}

// ── Quick-launch cards ────────────────────────────────────────────────────────

function QuickCard({ icon, title, desc, color, onClick }) {
  return (
    <button onClick={onClick}
      className={`flex-1 min-w-[140px] bg-gray-800 hover:bg-gray-750 border ${color} rounded-xl p-4 text-left
                  transition-all hover:scale-[1.02] active:scale-[0.98] group`}>
      <span className="text-2xl block mb-2">{icon}</span>
      <p className="text-sm font-semibold text-white group-hover:text-white">{title}</p>
      <p className="text-[11px] text-gray-500 mt-0.5 leading-snug">{desc}</p>
    </button>
  )
}

// ── Recommendations widget ────────────────────────────────────────────────────

function RecommendationsWidget({ accountId }) {
  const [rec, setRec] = useState(null)
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    if (!accountId) return
    setLoading(true)
    fetch(`${API}/api/accounts/${accountId}/recommendations`)
      .then(r => r.json())
      .then(d => { setRec(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [accountId])

  if (loading) {
    return (
      <div className="bg-gray-800 rounded-xl p-5 animate-pulse">
        <div className="h-4 bg-gray-700 rounded w-1/3 mb-3" />
        <div className="h-3 bg-gray-700 rounded w-full mb-2" />
        <div className="h-3 bg-gray-700 rounded w-2/3" />
      </div>
    )
  }
  if (!rec) return null

  function goToVideo() {
    // Navigate to Video Studio — it will pick up active account automatically
    navigate('/video')
  }

  return (
    <div className="bg-gray-800 rounded-xl p-5 space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-gray-300 flex items-center gap-2">
          <span className="text-purple-400">✦</span> Personalized for {rec.account_name}
        </h2>
        <span className="text-[10px] text-gray-600">AI-powered</span>
      </div>

      {/* Niche summary */}
      {rec.niche && (
        <div className="bg-gray-900/60 rounded-lg p-3">
          <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1">Account Focus</p>
          <p className="text-xs text-gray-300 leading-relaxed line-clamp-2">{rec.niche}</p>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        {/* Next pillar */}
        {rec.next_pillar && (
          <div className="bg-emerald-900/20 border border-emerald-700/30 rounded-lg p-3">
            <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1">Next Recommended</p>
            <p className="text-sm font-semibold text-emerald-300">{rec.next_pillar}</p>
            <button onClick={goToVideo}
              className="mt-2 text-[10px] text-emerald-500 hover:text-emerald-300 underline underline-offset-2">
              Create video →
            </button>
          </div>
        )}

        {/* Posting schedule */}
        {(rec.best_days?.length > 0 || rec.best_times?.length > 0) && (
          <div className="bg-blue-900/20 border border-blue-700/30 rounded-lg p-3">
            <p className="text-[10px] text-gray-500 uppercase tracking-wider mb-1">Best Times</p>
            <p className="text-xs text-blue-300">{rec.best_times?.join(' · ') || '—'}</p>
            <p className="text-[10px] text-gray-500 mt-1">{rec.best_days?.slice(0,3).join(', ')}{rec.best_days?.length > 3 ? '…' : ''}</p>
          </div>
        )}
      </div>

      {/* Content tip */}
      {rec.content_tip && (
        <div className="flex items-start gap-2 bg-amber-900/15 border border-amber-700/25 rounded-lg p-3">
          <span className="text-amber-400 mt-0.5">💡</span>
          <p className="text-xs text-amber-200/80 leading-relaxed">{rec.content_tip}</p>
        </div>
      )}

      {/* Goals tags */}
      {rec.content_goals?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          <span className="text-[10px] text-gray-600 self-center">Goals:</span>
          {rec.content_goals.map(g => (
            <span key={g} className="px-2 py-0.5 text-[10px] bg-purple-900/30 border border-purple-700/30 rounded-full text-purple-300">
              {g}
            </span>
          ))}
        </div>
      )}

      {/* Pillar usage bars */}
      {rec.all_pillars?.length > 0 && Object.keys(rec.pillar_usage || {}).length > 0 && (
        <div className="space-y-1.5">
          <p className="text-[10px] text-gray-600 uppercase tracking-wider">Pillar Activity (14d)</p>
          {rec.all_pillars.slice(0, 5).map(p => {
            const cnt = rec.pillar_usage?.[p] || 0
            const max = Math.max(...Object.values(rec.pillar_usage || {}), 1)
            const pct = Math.round((cnt / max) * 100)
            return (
              <div key={p} className="flex items-center gap-2">
                <span className="text-[10px] text-gray-500 w-28 truncate shrink-0">{p}</span>
                <div className="flex-1 h-1.5 bg-gray-700 rounded-full overflow-hidden">
                  <div className="h-full bg-emerald-500/60 rounded-full" style={{ width: `${pct}%` }} />
                </div>
                <span className="text-[10px] text-gray-600 w-5 text-right">{cnt}</span>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

// ── Main ──────────────────────────────────────────────────────────────────────

export default function Dashboard() {
  const { active } = useAccount()
  const navigate   = useNavigate()
  const [stats, setStats] = useState(null)

  useEffect(() => {
    fetch(`${API}/api/dashboard/stats`)
      .then(r => r.json())
      .then(setStats)
      .catch(() => {})
  }, [])

  const summary = stats?.task_summary ?? {}
  const total   = Object.values(summary).reduce((a, b) => a + b, 0)

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* ── Page header ── */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Dashboard</h1>
          {active && (
            <p className="text-sm text-gray-400 mt-0.5">
              Workspace for <span className="text-emerald-400 font-medium">{active.name}</span>
              {active.niche && (
                <span className="text-gray-600"> · {active.niche.slice(0, 60)}{active.niche.length > 60 ? '…' : ''}</span>
              )}
            </p>
          )}
        </div>
        {active && (
          <div className="flex items-center gap-1.5 shrink-0">
            <div className="w-2 h-2 rounded-full bg-emerald-400" />
            <span className="text-xs text-gray-400">{active.name} active</span>
          </div>
        )}
      </div>

      {/* ── Stats row ── */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total Tasks" value={total} />
        <StatCard label="Done"         value={summary.done   ?? 0} color="text-emerald-400" />
        <StatCard label="Failed"       value={summary.failed ?? 0} color="text-red-400" />
        <StatCard label="Missed Posts" value={stats?.missed_posts ?? 0} color="text-yellow-400" />
      </div>

      {/* ── Two-column layout ── */}
      <div className="grid md:grid-cols-2 gap-6">

        {/* Left: recommendations */}
        <div className="space-y-4">
          {active
            ? <RecommendationsWidget accountId={active.id} />
            : (
              <div className="bg-gray-800 rounded-xl p-5 text-center space-y-3">
                <p className="text-gray-500 text-sm">No account selected.</p>
                <button onClick={() => navigate('/accounts')}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs rounded-lg">
                  Set up an account →
                </button>
              </div>
            )
          }
        </div>

        {/* Right: quick launch + recent tasks */}
        <div className="space-y-4">
          {/* Quick-launch */}
          <div className="bg-gray-800 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-gray-300 mb-3">Quick Launch</h2>
            <div className="flex flex-wrap gap-2">
              <QuickCard
                icon="▶"
                title="Video Studio"
                desc={active?.pillars?.[0] ? `Try "${active.pillars[0]}"` : 'Create a Reel'}
                color="border-emerald-700/40 hover:border-emerald-600/60"
                onClick={() => navigate('/video')}
              />
              <QuickCard
                icon="⬛"
                title="Image Studio"
                desc={active?.niche ? active.niche.split(',')[0].trim() : 'Generate visuals'}
                color="border-blue-700/40 hover:border-blue-600/60"
                onClick={() => navigate('/image')}
              />
              <QuickCard
                icon="⚙"
                title="Automation"
                desc={active ? `${active.name} pipeline` : 'Run the pipeline'}
                color="border-purple-700/40 hover:border-purple-600/60"
                onClick={() => navigate('/automation')}
              />
              <QuickCard
                icon="◈"
                title="News Engine"
                desc="Catch today's trends"
                color="border-gray-700/40 hover:border-gray-600/60"
                onClick={() => navigate('/news')}
              />
            </div>
          </div>

          {/* Recent tasks */}
          <div className="bg-gray-800 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-gray-300 mb-3">Recent Tasks</h2>
            {stats?.recent_tasks?.length ? (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-xs text-gray-500 border-b border-gray-700">
                    <th className="text-left pb-2">Pillar</th>
                    <th className="text-left pb-2">Topic</th>
                    <th className="text-left pb-2">Status</th>
                    <th className="text-left pb-2 hidden md:table-cell">Created</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.recent_tasks.map((t, i) => (
                    <tr key={i} className="border-b border-gray-700/50">
                      <td className="py-2 text-emerald-400 font-mono text-xs whitespace-nowrap">{t.pillar?.replace(/_/g,' ') ?? '—'}</td>
                      <td className="py-2 text-gray-300 truncate max-w-[140px]">{t.topic}</td>
                      <td className="py-2"><StatusDot status={t.status} /></td>
                      <td className="py-2 text-gray-500 text-xs hidden md:table-cell">{fmt(t.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-gray-600 text-sm">No tasks yet.</p>
            )}
          </div>
        </div>
      </div>

      {/* ── Account pillars quick-strip ── */}
      {active?.pillars?.length > 0 && (
        <div className="bg-gray-800/60 border border-gray-700/50 rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-semibold text-gray-400">
              {active.name} Content Pillars
            </p>
            <button onClick={() => navigate('/accounts')}
              className="text-[10px] text-gray-600 hover:text-gray-300 underline underline-offset-2">
              Manage →
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {active.pillars.map((p, i) => (
              <button key={p} onClick={() => navigate('/video')}
                className="px-3 py-1.5 text-xs rounded-lg bg-gray-700/60 hover:bg-emerald-900/40
                           border border-gray-600/40 hover:border-emerald-700/50
                           text-gray-400 hover:text-emerald-300 transition-all flex items-center gap-1.5">
                <span className="text-[10px]">▶</span> {p}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
