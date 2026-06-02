import { useState, useEffect, useCallback } from 'react'
import { useAccount } from '../contexts/AccountContext'

const PILLARS = [
  'BALITA_NGAYON','JOB_ALERT','OFW_PAMILYA',
  'LUTONG_PALAWAN','HIWAGA_KALIKASAN','KALIKASAN_PALAWAN','GOV_SCHEMES',
]

const PILLAR_COLOR = {
  BALITA_NGAYON:     'bg-blue-900  text-blue-300',
  JOB_ALERT:         'bg-amber-900 text-amber-300',
  OFW_PAMILYA:       'bg-purple-900 text-purple-300',
  LUTONG_PALAWAN:    'bg-orange-900 text-orange-300',
  HIWAGA_KALIKASAN:  'bg-teal-900  text-teal-300',
  KALIKASAN_PALAWAN: 'bg-green-900 text-green-300',
  GOV_SCHEMES:       'bg-cyan-900  text-cyan-300',
}

const STATUS_DOT = {
  posted:  'bg-emerald-400',
  failed:  'bg-red-400',
  missed:  'bg-yellow-400',
  running: 'bg-blue-400 animate-pulse',
  pending: 'bg-gray-500',
}

// ── helpers ──────────────────────────────────────────────────────────────────

function fmt(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('en-PH', {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit',
  })
}

function PillarBadge({ pillar }) {
  const cls = PILLAR_COLOR[pillar] ?? 'bg-gray-800 text-gray-400'
  return (
    <span className={`text-xs font-mono px-2 py-0.5 rounded-full ${cls}`}>
      {pillar?.replace(/_/g, ' ') ?? '—'}
    </span>
  )
}

// ── Status card ───────────────────────────────────────────────────────────────

function StatusCard({ st, onStart, onPause, onResume, onStop }) {
  const [interval, setInterval] = useState(90)

  if (!st) return (
    <div className="bg-gray-800 rounded-xl p-5 animate-pulse h-40" />
  )

  const running = st.running
  const paused  = st.paused

  return (
    <div className="bg-gray-800 rounded-xl p-5 space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wide">
          Scheduler Status
        </h2>
        <div className="flex items-center gap-2">
          <span className={`w-2.5 h-2.5 rounded-full ${
            !running ? 'bg-gray-500' : paused ? 'bg-yellow-400' : 'bg-emerald-400 animate-pulse'
          }`} />
          <span className="text-xs text-gray-400">
            {!running ? 'Stopped' : paused ? 'Paused' : 'Running'}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 text-xs text-gray-400">
        <div>
          <p className="text-gray-600 uppercase tracking-wide mb-0.5">Interval</p>
          <p className="text-white">{st.interval_min} min</p>
        </div>
        <div>
          <p className="text-gray-600 uppercase tracking-wide mb-0.5">Started</p>
          <p className="text-white">{fmt(st.started_at)}</p>
        </div>
        <div>
          <p className="text-gray-600 uppercase tracking-wide mb-0.5">Last Run</p>
          <p className="text-white">{fmt(st.last_run_at)}</p>
        </div>
        <div>
          <p className="text-gray-600 uppercase tracking-wide mb-0.5">Next Run</p>
          <p className="text-white">{fmt(st.next_run_at)}</p>
        </div>
      </div>

      <div className="flex gap-2 flex-wrap">
        {!running && (
          <>
            <input
              type="number" min={30} max={360} value={interval}
              onChange={e => setInterval(Number(e.target.value))}
              className="w-20 bg-gray-700 text-white text-xs rounded-lg px-2 py-1.5
                         border border-gray-600 outline-none focus:ring-1 focus:ring-emerald-500"
              title="Interval (minutes)"
            />
            <button onClick={() => onStart(interval)}
              className="flex-1 bg-emerald-600 hover:bg-emerald-500 text-white text-xs
                         font-semibold py-1.5 px-3 rounded-lg transition-colors">
              Start Automation
            </button>
          </>
        )}
        {running && !paused && (
          <button onClick={onPause}
            className="flex-1 bg-yellow-700 hover:bg-yellow-600 text-white text-xs
                       font-semibold py-1.5 px-3 rounded-lg transition-colors">
            Pause
          </button>
        )}
        {running && paused && (
          <button onClick={onResume}
            className="flex-1 bg-emerald-700 hover:bg-emerald-600 text-white text-xs
                       font-semibold py-1.5 px-3 rounded-lg transition-colors">
            Resume
          </button>
        )}
        {running && (
          <button onClick={onStop}
            className="bg-red-900 hover:bg-red-800 text-red-300 text-xs
                       font-semibold py-1.5 px-3 rounded-lg transition-colors">
            Stop
          </button>
        )}
      </div>
    </div>
  )
}

// ── Today count card ──────────────────────────────────────────────────────────

function TodayCard({ history }) {
  const today = new Date().toDateString()
  const count = (history ?? []).filter(r =>
    r.status === 'posted' && new Date(r.posted_at).toDateString() === today
  ).length

  return (
    <div className="bg-gray-800 rounded-xl p-5 flex items-center justify-between">
      <div>
        <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Posts Today</p>
        <p className={`text-4xl font-bold ${count >= 3 ? 'text-red-400' : 'text-emerald-400'}`}>
          {count}
          <span className="text-sm text-gray-500 font-normal"> / 3</span>
        </p>
      </div>
      {count >= 3 && (
        <span className="text-xs bg-red-900/50 text-red-300 px-3 py-1 rounded-full">
          Daily limit reached
        </span>
      )}
    </div>
  )
}

// ── Manual trigger card ───────────────────────────────────────────────────────

function RunNowCard({ onRun, loading, accountPillars = [] }) {
  const [pillar, setPillar] = useState('')
  const [topic, setTopic]   = useState('')

  // Merge account custom pillars with built-in PILLARS (account pillars first)
  const allPillars = accountPillars.length > 0
    ? [...accountPillars, ...PILLARS.filter(p => !accountPillars.includes(p))]
    : PILLARS

  return (
    <div className="bg-gray-800 rounded-xl p-5 space-y-4">
      <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wide">
        Manual Trigger
      </h2>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-xs text-gray-500 mb-1">Pillar (optional)</label>
          <select value={pillar} onChange={e => setPillar(e.target.value)}
            className="w-full bg-gray-700 text-white text-xs rounded-lg px-2.5 py-2
                       outline-none focus:ring-1 focus:ring-emerald-500 border border-gray-600">
            <option value="">Auto-select</option>
            {accountPillars.length > 0 && (
              <optgroup label="Account Pillars">
                {accountPillars.map(p => <option key={`acc-${p}`} value={p}>{p}</option>)}
              </optgroup>
            )}
            <optgroup label="Built-in Pillars">
              {PILLARS.map(p => <option key={p} value={p}>{p.replace(/_/g, ' ')}</option>)}
            </optgroup>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Topic (optional)</label>
          <input value={topic} onChange={e => setTopic(e.target.value)}
            placeholder="Leave blank for auto"
            className="w-full bg-gray-700 text-white text-xs rounded-lg px-2.5 py-2
                       outline-none focus:ring-1 focus:ring-emerald-500 border border-gray-600
                       placeholder-gray-600" />
        </div>
      </div>
      <button
        onClick={() => onRun(pillar || null, topic || null)}
        disabled={loading}
        className="w-full bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                   disabled:cursor-not-allowed text-white text-sm font-semibold
                   py-2.5 rounded-lg transition-colors">
        {loading ? 'Running pipeline…' : 'Run Pipeline Now'}
      </button>
    </div>
  )
}

// ── Last result card ──────────────────────────────────────────────────────────

function LastResultCard({ result }) {
  if (!result) return null
  const [expanded, setExpanded] = useState(false)

  const blocked = result.blocked
  const status  = result.status

  return (
    <div className={`rounded-xl p-4 space-y-2 border ${
      blocked || status === 'failed'
        ? 'bg-red-950/30 border-red-800/40'
        : 'bg-emerald-950/30 border-emerald-800/40'
    }`}>
      <div className="flex items-center justify-between">
        <p className="text-xs text-gray-400 uppercase tracking-wide">Last Run Result</p>
        {result.pillar && <PillarBadge pillar={result.pillar} />}
      </div>

      {blocked ? (
        <p className="text-sm text-red-300">{result.block_reason}</p>
      ) : status === 'failed' ? (
        <p className="text-sm text-red-300">
          Failed at <span className="font-mono">{result.stage_failed ?? 'pipeline'}</span>
          {result.error && ` — ${result.error}`}
        </p>
      ) : (
        <p className="text-sm text-emerald-300">
          Posted successfully · task #{result.task_id}
        </p>
      )}

      {result.topic && (
        <p className="text-xs text-gray-500">Topic: {result.topic}</p>
      )}

      {result.caption?.caption && (
        <div>
          <button onClick={() => setExpanded(x => !x)}
            className="text-xs text-emerald-400 hover:text-emerald-300 transition-colors">
            {expanded ? 'Hide' : 'Show'} caption
          </button>
          {expanded && (
            <pre className="mt-2 text-xs text-gray-300 bg-gray-900 rounded-lg p-3
                            whitespace-pre-wrap font-sans leading-relaxed max-h-48 overflow-y-auto">
              {result.caption.caption}
            </pre>
          )}
        </div>
      )}
    </div>
  )
}

// ── History table ─────────────────────────────────────────────────────────────

function HistoryTable({ history, loading, onRefresh }) {
  return (
    <div className="bg-gray-800 rounded-xl p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wide">
          Post History
        </h2>
        <button onClick={onRefresh} disabled={loading}
          className="text-xs text-emerald-400 hover:text-emerald-300 disabled:opacity-40 transition-colors">
          {loading ? 'Loading…' : 'Refresh'}
        </button>
      </div>

      {!history ? (
        <p className="text-xs text-gray-600">Wala pang history. I-refresh para makita.</p>
      ) : history.length === 0 ? (
        <p className="text-xs text-gray-600">Walang naka-post pa.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-gray-500 border-b border-gray-700">
                <th className="text-left pb-2 pr-3">Pillar</th>
                <th className="text-left pb-2 pr-3">Status</th>
                <th className="text-left pb-2 pr-3">Topic</th>
                <th className="text-left pb-2">Posted At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-700/50">
              {history.map(row => (
                <tr key={row.id} className="hover:bg-gray-700/30 transition-colors">
                  <td className="py-2 pr-3">
                    <PillarBadge pillar={row.pillar} />
                  </td>
                  <td className="py-2 pr-3">
                    <div className="flex items-center gap-1.5">
                      <span className={`w-1.5 h-1.5 rounded-full ${STATUS_DOT[row.status] ?? 'bg-gray-500'}`} />
                      <span className="text-gray-400 capitalize">{row.status}</span>
                    </div>
                  </td>
                  <td className="py-2 pr-3 text-gray-400 max-w-[200px] truncate">
                    {row.topic ?? '—'}
                  </td>
                  <td className="py-2 text-gray-500">{fmt(row.posted_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ── Missed posts alert ────────────────────────────────────────────────────────

function MissedAlert({ missed }) {
  if (!missed || missed.length === 0) return null
  return (
    <div className="bg-yellow-950/40 border border-yellow-800/40 rounded-xl p-4">
      <p className="text-xs font-semibold text-yellow-400 mb-2">
        {missed.length} Missed Post{missed.length > 1 ? 's' : ''} Detected
      </p>
      <div className="space-y-1">
        {missed.map(r => (
          <div key={r.id} className="flex items-center gap-2 text-xs text-yellow-300/70">
            <PillarBadge pillar={r.pillar} />
            <span>scheduled {fmt(r.scheduled_at)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function Automation() {
  const { active } = useAccount()
  const [status,      setStatus]      = useState(null)
  const [history,     setHistory]     = useState(null)
  const [missed,      setMissed]      = useState(null)
  const [lastResult,  setLastResult]  = useState(null)
  const [runLoading,  setRunLoading]  = useState(false)
  const [histLoading, setHistLoading] = useState(false)
  const [error,       setError]       = useState('')

  const fetchStatus = useCallback(async () => {
    try {
      const res = await fetch('/api/automation/status')
      const data = await res.json()
      setStatus(data)
      if (data.last_result) setLastResult(data.last_result)
    } catch (_) {}
  }, [])

  const fetchHistory = useCallback(async () => {
    setHistLoading(true)
    try {
      const [hRes, mRes] = await Promise.all([
        fetch('/api/automation/history?limit=30'),
        fetch('/api/automation/missed'),
      ])
      const hData = await hRes.json()
      const mData = await mRes.json()
      setHistory(hData.history)
      setMissed(mData.missed)
    } catch (_) {} finally {
      setHistLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchStatus()
    fetchHistory()
    const id = setInterval(fetchStatus, 15000)
    return () => clearInterval(id)
  }, [fetchStatus, fetchHistory])

  const safeJson = async (res) => {
    try { return await res.json() }
    catch { return { detail: `Server error (${res.status})` } }
  }

  const apiCall = async (path, method = 'POST', body = null) => {
    setError('')
    try {
      const opts = { method, headers: { 'Content-Type': 'application/json' } }
      if (body) opts.body = JSON.stringify(body)
      const res  = await fetch(`/api/automation/${path}`, opts)
      const data = await safeJson(res)
      if (!res.ok) throw new Error(data.detail ?? 'Request failed')
      await fetchStatus()
      return data
    } catch (e) {
      setError(e.message)
    }
  }

  const handleStart   = (interval_min) => apiCall('start',  'POST', { interval_min })
  const handlePause   = ()             => apiCall('pause')
  const handleResume  = ()             => apiCall('resume')
  const handleStop    = ()             => apiCall('stop')

  const handleRunNow = async (pillar, topic) => {
    setRunLoading(true)
    setError('')
    try {
      const res  = await fetch('/api/automation/run-now', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pillar, topic, account_id: active?.id }),
      })
      const data = await safeJson(res)
      if (!res.ok) throw new Error(data.detail ?? 'Run failed')
      setLastResult(data)
      await fetchHistory()
      await fetchStatus()
    } catch (e) {
      setError(e.message)
    } finally {
      setRunLoading(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-white">Automation</h1>
        <p className="text-sm text-gray-400 mt-1">
          APScheduler pipeline — 3-pass content generation, auto-recovery.
          {active && <span className="ml-1 text-emerald-400">· {active.name}</span>}
        </p>
        {active?.pillars?.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-2">
            <span className="text-[10px] text-gray-600">Account pillars:</span>
            {active.pillars.map(p => (
              <span key={p} className="px-1.5 py-0.5 text-[10px] bg-gray-700/60 rounded text-gray-400">{p}</span>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="bg-red-900/30 border border-red-700/40 rounded-xl px-4 py-3">
          <p className="text-sm text-red-300">{error}</p>
        </div>
      )}

      <MissedAlert missed={missed} />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <StatusCard
          st={status}
          onStart={handleStart}
          onPause={handlePause}
          onResume={handleResume}
          onStop={handleStop}
        />
        <TodayCard history={history} />
      </div>

      <RunNowCard onRun={handleRunNow} loading={runLoading} accountPillars={active?.pillars || []} />

      {lastResult && <LastResultCard result={lastResult} />}

      <HistoryTable
        history={history}
        loading={histLoading}
        onRefresh={fetchHistory}
      />
    </div>
  )
}
