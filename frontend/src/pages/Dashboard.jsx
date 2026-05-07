import { useState, useEffect } from 'react'
import StatusDot from '../components/StatusDot'

export default function Dashboard() {
  const [stats, setStats] = useState(null)

  useEffect(() => {
    fetch('/api/dashboard/stats')
      .then(r => r.json())
      .then(setStats)
      .catch(() => {})
  }, [])

  const summary = stats?.task_summary ?? {}
  const total = Object.values(summary).reduce((a, b) => a + b, 0)

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <h1 className="text-2xl font-bold text-white">Dashboard</h1>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Total Tasks', value: total, color: 'text-white' },
          { label: 'Done',        value: summary.done    ?? 0, color: 'text-emerald-400' },
          { label: 'Failed',      value: summary.failed  ?? 0, color: 'text-red-400'     },
          { label: 'Missed Posts',value: stats?.missed_posts ?? 0, color: 'text-yellow-400' },
        ].map(({ label, value, color }) => (
          <div key={label} className="bg-gray-800 rounded-xl p-4">
            <p className="text-xs text-gray-400 mb-1">{label}</p>
            <p className={`text-3xl font-bold ${color}`}>{value}</p>
          </div>
        ))}
      </div>

      <div className="bg-gray-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-gray-300 mb-3">Recent Tasks</h2>
        {stats?.recent_tasks?.length ? (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-gray-500 border-b border-gray-700">
                <th className="text-left pb-2">Pillar</th>
                <th className="text-left pb-2">Topic</th>
                <th className="text-left pb-2">Status</th>
                <th className="text-left pb-2">Created</th>
              </tr>
            </thead>
            <tbody>
              {stats.recent_tasks.map((t, i) => (
                <tr key={i} className="border-b border-gray-700/50">
                  <td className="py-2 text-emerald-400 font-mono text-xs">{t.pillar}</td>
                  <td className="py-2 text-gray-300 truncate max-w-xs">{t.topic}</td>
                  <td className="py-2">
                    <StatusDot status={t.status} />
                  </td>
                  <td className="py-2 text-gray-500 text-xs">{t.created_at?.slice(0, 16)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-gray-600 text-sm">No tasks yet.</p>
        )}
      </div>
    </div>
  )
}
