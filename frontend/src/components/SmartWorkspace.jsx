/**
 * SmartWorkspace — contextual account banner shown at the top of every page.
 * Shows active account identity + personalised quick-actions + niche snippet.
 * Collapsible. Only renders when an account is active.
 */
import { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { useAccount } from '../contexts/AccountContext'

const API = 'http://localhost:8765'

// Pages where we suppress the banner (it's shown inline there)
const SUPPRESS_PATHS = ['/accounts']

export default function SmartWorkspace() {
  const { active } = useAccount()
  const navigate   = useNavigate()
  const location   = useLocation()
  const [open, setOpen]   = useState(false)
  const [rec, setRec]     = useState(null)
  const [loading, setLoading] = useState(false)

  const suppressed = SUPPRESS_PATHS.includes(location.pathname)

  // Load recommendations when we open the panel OR when account changes
  useEffect(() => {
    if (!active?.id || !open) return
    setLoading(true)
    fetch(`${API}/api/accounts/${active.id}/recommendations`)
      .then(r => r.json())
      .then(d => { setRec(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [active?.id, open])

  // Reset rec when account changes
  useEffect(() => { setRec(null) }, [active?.id])

  if (!active || suppressed) return null

  // Tone indicators
  const tone      = rec?.brand_tone || {}
  const formality = tone.formality ?? 50
  const energy    = tone.energy    ?? 50

  return (
    <div className="border-b border-gray-700/60 bg-gray-800/40 backdrop-blur-sm">
      {/* ── Collapsed bar ── */}
      <div className="flex items-center gap-3 px-4 py-2">
        {/* Account identity */}
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
          <span className="text-xs font-semibold text-white truncate max-w-[120px]">{active.name}</span>
          <span className="text-[10px] text-gray-500 hidden sm:block">
            {active.language === 'tl' ? 'Taglish' : active.language?.toUpperCase()}
          </span>
        </div>

        {/* Niche snippet */}
        {active.niche && (
          <span className="text-[10px] text-gray-500 truncate hidden md:block flex-1">
            {active.niche.slice(0, 70)}{active.niche.length > 70 ? '…' : ''}
          </span>
        )}

        {/* Quick-launch pills */}
        <div className="flex items-center gap-1.5 ml-auto shrink-0">
          <button onClick={() => navigate('/video')}
            className="px-2.5 py-1 text-[10px] bg-emerald-900/40 hover:bg-emerald-800/60
                       border border-emerald-700/40 text-emerald-300 rounded-full transition-colors">
            ▶ Video
          </button>
          <button onClick={() => navigate('/image')}
            className="px-2.5 py-1 text-[10px] bg-blue-900/30 hover:bg-blue-800/50
                       border border-blue-700/30 text-blue-300 rounded-full transition-colors">
            ⬛ Image
          </button>
          <button onClick={() => navigate('/automation')}
            className="px-2.5 py-1 text-[10px] bg-purple-900/30 hover:bg-purple-800/50
                       border border-purple-700/30 text-purple-300 rounded-full transition-colors hidden sm:block">
            ⚙ Auto
          </button>

          {/* Expand toggle */}
          <button onClick={() => setOpen(o => !o)}
            className="px-2 py-1 text-[10px] text-gray-500 hover:text-gray-300 transition-colors ml-1">
            {open ? '▲ Less' : '▼ More'}
          </button>
        </div>
      </div>

      {/* ── Expanded panel ── */}
      {open && (
        <div className="px-4 pb-4 grid sm:grid-cols-2 lg:grid-cols-4 gap-3">

          {/* Card 1: Account Focus */}
          <div className="bg-gray-800 rounded-xl p-3 space-y-2">
            <p className="text-[10px] text-gray-500 uppercase tracking-wider">Account Focus</p>
            {active.niche
              ? <p className="text-xs text-gray-300 leading-relaxed line-clamp-3">{active.niche}</p>
              : <p className="text-xs text-gray-600 italic">No niche set</p>
            }
            {active.pillars?.length > 0 && (
              <div className="flex flex-wrap gap-1 pt-1">
                {active.pillars.slice(0, 4).map(p => (
                  <span key={p} className="px-1.5 py-0.5 text-[9px] bg-gray-700/60 rounded text-gray-500">{p}</span>
                ))}
                {active.pillars.length > 4 && (
                  <span className="px-1.5 py-0.5 text-[9px] text-gray-600">+{active.pillars.length - 4}</span>
                )}
              </div>
            )}
          </div>

          {/* Card 2: Next Recommendation */}
          <div className="bg-gray-800 rounded-xl p-3 space-y-2">
            <p className="text-[10px] text-gray-500 uppercase tracking-wider">What to create next</p>
            {loading ? (
              <div className="animate-pulse space-y-1.5">
                <div className="h-3 bg-gray-700 rounded w-3/4" />
                <div className="h-3 bg-gray-700 rounded w-1/2" />
              </div>
            ) : rec?.next_pillar ? (
              <>
                <p className="text-sm font-semibold text-emerald-300">{rec.next_pillar}</p>
                {rec.content_tip && (
                  <p className="text-[10px] text-gray-500 leading-relaxed line-clamp-2">{rec.content_tip}</p>
                )}
                <button onClick={() => navigate('/video')}
                  className="text-[10px] text-emerald-500 hover:text-emerald-300 underline underline-offset-2">
                  Open Video Studio →
                </button>
              </>
            ) : (
              <p className="text-xs text-gray-600">Add pillars to get recommendations</p>
            )}
          </div>

          {/* Card 3: Brand Tone */}
          <div className="bg-gray-800 rounded-xl p-3 space-y-2">
            <p className="text-[10px] text-gray-500 uppercase tracking-wider">Brand Tone</p>
            {rec?.brand_tone && Object.keys(rec.brand_tone).length > 0 ? (
              <div className="space-y-2.5">
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-[9px] text-gray-600">Casual</span>
                    <span className="text-[9px] text-gray-600">Professional</span>
                  </div>
                  <div className="h-1.5 bg-gray-700 rounded-full">
                    <div className="h-full bg-blue-500/70 rounded-full" style={{ width: `${formality}%` }} />
                  </div>
                </div>
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-[9px] text-gray-600">Calm</span>
                    <span className="text-[9px] text-gray-600">Energetic</span>
                  </div>
                  <div className="h-1.5 bg-gray-700 rounded-full">
                    <div className="h-full bg-orange-500/70 rounded-full" style={{ width: `${energy}%` }} />
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-xs text-gray-600">Not configured</p>
            )}
            <button onClick={() => navigate('/accounts')}
              className="text-[10px] text-gray-500 hover:text-gray-300 underline underline-offset-2">
              Edit preferences →
            </button>
          </div>

          {/* Card 4: Schedule + Goals */}
          <div className="bg-gray-800 rounded-xl p-3 space-y-2">
            <p className="text-[10px] text-gray-500 uppercase tracking-wider">Schedule & Goals</p>
            {loading ? (
              <div className="animate-pulse h-3 bg-gray-700 rounded w-2/3" />
            ) : (
              <>
                {rec?.best_times?.length > 0 && (
                  <p className="text-xs text-blue-300">{rec.best_times.join(' · ')}</p>
                )}
                {rec?.content_goals?.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {rec.content_goals.map(g => (
                      <span key={g} className="px-1.5 py-0.5 text-[9px] bg-purple-900/30 border border-purple-700/30 rounded text-purple-300">{g}</span>
                    ))}
                  </div>
                )}
                {!rec?.best_times?.length && !rec?.content_goals?.length && (
                  <p className="text-xs text-gray-600">Set a schedule in Preferences</p>
                )}
                {rec?.auto_post && (
                  <div className="flex items-center gap-1.5">
                    <div className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                    <span className="text-[10px] text-emerald-300">Auto-post enabled</span>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
