import { useState } from 'react'

const PILLAR_COLORS = {
  BALITA_NGAYON:     'bg-blue-900/50 text-blue-300',
  JOB_ALERT:         'bg-amber-900/50 text-amber-300',
  OFW_PAMILYA:       'bg-purple-900/50 text-purple-300',
  LUTONG_PALAWAN:    'bg-orange-900/50 text-orange-300',
  HIWAGA_KALIKASAN:  'bg-teal-900/50 text-teal-300',
  KALIKASAN_PALAWAN: 'bg-emerald-900/50 text-emerald-300',
  GOV_SCHEMES:       'bg-indigo-900/50 text-indigo-300',
}

const REC_STYLE = {
  POST:    'bg-emerald-900/40 text-emerald-300 border border-emerald-700',
  SKIP:    'bg-gray-700/50 text-gray-400 border border-gray-600',
  BLOCKED: 'bg-red-900/40 text-red-300 border border-red-700',
}

const AXIS_LABELS = {
  axis1_local:       'Local',
  axis2_pillar:      'Pillar',
  axis3_engagement:  'Engage',
  axis4_safety:      'Safety',
}

function scoreColor(n) {
  if (n >= 8) return 'text-emerald-400'
  if (n >= 5) return 'text-yellow-400'
  return 'text-red-400'
}

function AxisBadge({ label, value }) {
  return (
    <div className="flex flex-col items-center gap-0.5">
      <span className={`text-sm font-bold ${scoreColor(value)}`}>{value}</span>
      <span className="text-xs text-gray-600">{label}</span>
    </div>
  )
}

function ArticleCard({ article, isTopPick }) {
  const [expanded, setExpanded] = useState(false)
  const rec = article.recommendation
  const pillar = article.recommended_pillar

  return (
    <div className={`bg-gray-800 rounded-xl p-4 space-y-3 border transition-colors
      ${isTopPick ? 'border-yellow-600/60' : 'border-gray-700/30'}`}>
      {/* Header row */}
      <div className="flex items-start gap-2 justify-between">
        <div className="flex items-center gap-2 flex-wrap">
          {isTopPick && (
            <span className="bg-yellow-700/50 text-yellow-300 text-xs px-2 py-0.5 rounded-full font-semibold">
              TOP PICK
            </span>
          )}
          {pillar && (
            <span className={`text-xs px-2 py-0.5 rounded-full ${PILLAR_COLORS[pillar] ?? 'bg-gray-700 text-gray-300'}`}>
              {pillar.replace(/_/g, ' ')}
            </span>
          )}
          <span className={`text-xs px-2 py-0.5 rounded-full font-semibold ${REC_STYLE[rec]}`}>
            {rec}
          </span>
        </div>
        <span className={`text-2xl font-bold shrink-0 ${scoreColor(article.composite_score)}`}>
          {article.composite_score?.toFixed(1)}
        </span>
      </div>

      {/* Title */}
      <p className="text-sm text-white leading-snug">{article.title}</p>

      {/* Axes */}
      <div className="flex gap-4 bg-gray-900/50 rounded-lg px-3 py-2">
        {Object.entries(AXIS_LABELS).map(([key, label]) => (
          <AxisBadge key={key} label={label} value={article[key] ?? 0} />
        ))}
      </div>

      {/* Content angle */}
      {rec === 'POST' && article.content_angle && (
        <p className="text-xs text-emerald-400 leading-relaxed">
          Angle: {article.content_angle}
        </p>
      )}

      {/* Skip/block reason */}
      {(rec === 'SKIP' || rec === 'BLOCKED') && article.skip_reason && (
        <p className="text-xs text-gray-500 leading-relaxed">
          {rec === 'BLOCKED' ? '⊘ ' : '— '}{article.skip_reason}
        </p>
      )}

      {/* Source toggle */}
      <button
        onClick={() => setExpanded(!expanded)}
        className="text-xs text-gray-600 hover:text-gray-400 transition-colors"
      >
        {expanded ? 'Hide details ▲' : 'Article ID: ' + article.article_id + ' ▼'}
      </button>
      {expanded && (
        <p className="text-xs text-gray-500 font-mono bg-gray-900 rounded p-2">
          id: {article.article_id}
        </p>
      )}
    </div>
  )
}

function StatBadge({ label, value, color }) {
  return (
    <div className="bg-gray-800 rounded-xl p-4 text-center">
      <p className={`text-2xl font-bold ${color}`}>{value}</p>
      <p className="text-xs text-gray-400 mt-1">{label}</p>
    </div>
  )
}

export default function NewsEngine() {
  const [result, setResult]   = useState(null)
  const [loading, setLoading] = useState(false)
  const [phase, setPhase]     = useState('idle') // idle | fetching | scoring | done
  const [error, setError]     = useState('')
  const [filter, setFilter]   = useState('ALL')  // ALL | POST | SKIP | BLOCKED

  const runPipeline = async () => {
    setLoading(true); setError(''); setResult(null); setPhase('fetching')
    try {
      // Single combined endpoint: fetch RSS → score
      setPhase('scoring')
      const res = await fetch('/api/news/pipeline')
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Pipeline failed')
      setResult(data)
      setPhase('done')
    } catch (e) {
      setError(e.message)
      setPhase('idle')
    } finally {
      setLoading(false)
    }
  }

  const articles = result?.scored_articles ?? []
  const filtered = filter === 'ALL' ? articles : articles.filter(a => a.recommendation === filter)

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">News Engine</h1>
          <p className="text-sm text-gray-400 mt-1">
            Fetches 6 RSS feeds then scores each article on 4 axes:
            Local Relevance, Pillar Fit, Engagement, Safety.
          </p>
        </div>
        <button
          onClick={runPipeline}
          disabled={loading}
          className="bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                     disabled:cursor-not-allowed text-white font-semibold
                     px-5 py-2.5 rounded-xl transition-colors text-sm shrink-0"
        >
          {loading
            ? phase === 'fetching' ? 'Fetching RSS…' : 'Scoring…'
            : 'Fetch & Score'
          }
        </button>
      </div>

      {error && (
        <div className="bg-red-900/20 border border-red-700 text-red-300 text-sm
                        rounded-xl px-4 py-3">
          {error}
        </div>
      )}

      {/* Stats row */}
      {result && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <StatBadge label="Articles Fetched"  value={result.articles_fetched ?? articles.length} color="text-white"        />
          <StatBadge label="Recommended POST"  value={result.post_count}        color="text-emerald-400" />
          <StatBadge label="Skipped"           value={articles.filter(a => a.recommendation === 'SKIP').length} color="text-gray-400" />
          <StatBadge label="Blocked"           value={result.blocked_count}     color="text-red-400"     />
        </div>
      )}

      {/* Filter tabs */}
      {result && (
        <div className="flex gap-2">
          {['ALL', 'POST', 'SKIP', 'BLOCKED'].map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`text-xs px-3 py-1.5 rounded-full font-medium transition-colors ${
                filter === f
                  ? 'bg-emerald-600 text-white'
                  : 'bg-gray-700 text-gray-400 hover:text-white'
              }`}
            >
              {f}
              {f !== 'ALL' && (
                <span className="ml-1.5 opacity-70">
                  {articles.filter(a => a.recommendation === f).length}
                </span>
              )}
            </button>
          ))}
        </div>
      )}

      {/* Axis legend */}
      {result && (
        <div className="flex gap-4 text-xs text-gray-500">
          <span>Axes (1-10):</span>
          <span><span className="text-emerald-400 font-bold">8-10</span> strong</span>
          <span><span className="text-yellow-400 font-bold">5-7</span> caution</span>
          <span><span className="text-red-400 font-bold">1-4</span> weak</span>
        </div>
      )}

      {/* Article grid */}
      {filtered.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {filtered.map(article => (
            <ArticleCard
              key={article.article_id}
              article={article}
              isTopPick={article.article_id === result?.top_pick}
            />
          ))}
        </div>
      )}

      {result && filtered.length === 0 && (
        <div className="bg-gray-800 rounded-xl p-8 text-center">
          <p className="text-gray-500 text-sm">No articles match this filter.</p>
        </div>
      )}

      {!result && !loading && (
        <div className="bg-gray-800 rounded-xl p-12 text-center space-y-2">
          <p className="text-gray-400">Click Fetch & Score to pull the latest news.</p>
          <p className="text-xs text-gray-600">
            Pulls from 6 Google News RSS feeds then runs 4-axis LLM scoring.
          </p>
        </div>
      )}
    </div>
  )
}
