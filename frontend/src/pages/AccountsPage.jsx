import { useEffect, useState } from 'react'
import { useAccount } from '../contexts/AccountContext'

const API = 'http://localhost:8765'

// ── Static options ────────────────────────────────────────────────────────────

const LANGUAGES = [
  { value: 'tl', label: 'Taglish (Filipino/English mix)' },
  { value: 'en', label: 'English' },
  { value: 'es', label: 'Spanish' },
  { value: 'id', label: 'Indonesian (Bahasa)' },
]

const TTS_VOICES = {
  tl: [
    { value: 'fil-PH-BlessicaNeural', label: 'Blessica (Filipino female)' },
    { value: 'fil-PH-AngeloNeural',   label: 'Angelo (Filipino male)' },
  ],
  en: [
    { value: 'en-US-JennyNeural',   label: 'Jenny (US English, female)' },
    { value: 'en-US-GuyNeural',     label: 'Guy (US English, male)' },
    { value: 'en-PH-RosaNeural',    label: 'Rosa (Philippine English, female)' },
    { value: 'en-GB-SoniaNeural',   label: 'Sonia (British English, female)' },
    { value: 'en-AU-NatashaNeural', label: 'Natasha (Australian English, female)' },
  ],
  es: [
    { value: 'es-MX-DaliaNeural',  label: 'Dalia (Mexican Spanish, female)' },
    { value: 'es-ES-ElviraNeural', label: 'Elvira (Spain Spanish, female)' },
  ],
  id: [
    { value: 'id-ID-GadisNeural', label: 'Gadis (Indonesian, female)' },
    { value: 'id-ID-ArdiNeural',  label: 'Ardi (Indonesian, male)' },
  ],
}

const DEFAULT_VOICE = {
  tl: 'fil-PH-BlessicaNeural',
  en: 'en-US-JennyNeural',
  es: 'es-MX-DaliaNeural',
  id: 'id-ID-GadisNeural',
}

// Built-in default pillars (shown as quick-add presets)
const DEFAULT_PILLARS = [
  'Balita Ngayon', 'Job Alert', 'OFW Pamilya',
  'Lutong Palawan', 'Hiwaga ng Kalikasan', 'Kalikasan Palawan', 'Gov Schemes',
]

const NICHE_SUGGESTIONS = [
  'Palawan community news, OFW families, local food and culture, Philippine government programs',
  'Travel, lifestyle, and adventure in Southeast Asia',
  'Filipino food recipes, cooking tips, and restaurant reviews',
  'Job opportunities, TESDA training, and career advice for Filipinos',
  'Philippine environment, conservation, and wildlife advocacy',
  'OFW life abroad, balikbayan tips, and family support',
  'Philippine government programs, scholarships, and citizen services',
  'Local Palawan tourism, beach destinations, and eco-travel',
  'Filipino parenting, family life, and community values',
  'Small business tips and entrepreneurship for Filipinos',
]

// ── Badge ─────────────────────────────────────────────────────────────────────

function Badge({ color = 'gray', children }) {
  const map = {
    green:  'bg-emerald-900/50 text-emerald-300 border border-emerald-700/50',
    gray:   'bg-gray-700/60 text-gray-400 border border-gray-600/40',
    blue:   'bg-blue-900/40 text-blue-300 border border-blue-700/40',
    red:    'bg-red-900/40 text-red-300 border border-red-700/40',
    purple: 'bg-purple-900/40 text-purple-300 border border-purple-700/40',
  }
  return (
    <span className={`inline-flex px-2 py-0.5 rounded text-xs font-medium ${map[color] || map.gray}`}>
      {children}
    </span>
  )
}

// ── Pillar Editor — Manual / AI / Hybrid ─────────────────────────────────────

function PillarEditor({ pillars, onChange, niche, language }) {
  const [mode,       setMode]       = useState('manual')   // 'manual' | 'ai' | 'hybrid'
  const [input,      setInput]      = useState('')
  const [suggesting, setSuggesting] = useState(false)
  const [suggestions,setSuggestions]= useState([])
  const [showPresets,setShowPresets]= useState(false)

  function addPillar(p) {
    const trimmed = p.trim()
    if (trimmed && !pillars.includes(trimmed)) onChange([...pillars, trimmed])
  }

  function removePillar(p) {
    onChange(pillars.filter(x => x !== p))
  }

  function handleKey(e) {
    if ((e.key === 'Enter' || e.key === ',') && input.trim()) {
      e.preventDefault()
      addPillar(input)
      setInput('')
    }
  }

  async function suggestAI() {
    if (!niche?.trim()) return
    setSuggesting(true); setSuggestions([])
    try {
      const r = await fetch(`${API}/api/accounts/suggest-pillars`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ niche, language, count: 8 }),
      })
      const d = await r.json()
      setSuggestions(d.pillars || [])
    } catch {}
    setSuggesting(false)
  }

  async function autoFill() {
    setSuggesting(true)
    try {
      const r = await fetch(`${API}/api/accounts/suggest-pillars`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ niche: niche || 'general content', language, count: 6 }),
      })
      const d = await r.json()
      if (d.pillars?.length) onChange(d.pillars)
    } catch {}
    setSuggesting(false)
  }

  return (
    <div className="space-y-3">
      {/* Mode tabs */}
      <div className="flex gap-1 bg-gray-900/50 p-0.5 rounded-lg w-fit">
        {[['manual', 'Manual'], ['ai', 'AI Auto'], ['hybrid', 'Hybrid']].map(([m, label]) => (
          <button key={m} onClick={() => setMode(m)}
            className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
              mode === m ? 'bg-gray-600 text-white' : 'text-gray-500 hover:text-gray-300'
            }`}>
            {m === 'ai' && '✦ '}{label}
          </button>
        ))}
      </div>

      {/* Current pillars as chips */}
      <div className="flex flex-wrap gap-1.5 min-h-[28px]">
        {pillars.map(p => (
          <span key={p} className="flex items-center gap-1 px-2.5 py-1 bg-emerald-900/40 border border-emerald-700/40 rounded-full text-xs text-emerald-300 group">
            {p}
            <button onClick={() => removePillar(p)}
              className="text-emerald-600 hover:text-red-400 transition-colors ml-0.5 leading-none">×</button>
          </span>
        ))}
        {pillars.length === 0 && (
          <span className="text-xs text-gray-600 italic">No pillars yet — add some below</span>
        )}
      </div>

      {/* Manual mode */}
      {mode === 'manual' && (
        <div className="space-y-2">
          <div className="flex gap-2">
            <input value={input} onChange={e => setInput(e.target.value)} onKeyDown={handleKey}
              placeholder='Type a pillar name and press Enter — e.g. "Quick Recipes"'
              className="flex-1 bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500" />
            <button onClick={() => { addPillar(input); setInput('') }} disabled={!input.trim()}
              className="px-3 py-2 bg-emerald-700 hover:bg-emerald-600 text-white text-sm rounded-lg disabled:opacity-40">
              + Add
            </button>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={() => setShowPresets(p => !p)}
              className="text-xs text-gray-500 hover:text-gray-300 underline underline-offset-2">
              {showPresets ? 'Hide' : 'Show'} built-in presets
            </button>
            <button onClick={() => onChange([])}
              className="text-xs text-gray-600 hover:text-red-400">Clear all</button>
          </div>
          {showPresets && (
            <div className="flex flex-wrap gap-1.5 p-2 bg-gray-900/40 rounded-lg">
              {DEFAULT_PILLARS.map(p => (
                <button key={p} onClick={() => addPillar(p)}
                  disabled={pillars.includes(p)}
                  className="px-2 py-0.5 text-xs rounded-full border transition-colors
                    disabled:border-gray-700 disabled:text-gray-700 disabled:cursor-default
                    border-gray-600 text-gray-400 hover:border-emerald-500 hover:text-emerald-300">
                  {pillars.includes(p) ? '✓ ' : '+ '}{p}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* AI Auto mode */}
      {mode === 'ai' && (
        <div className="space-y-2">
          <p className="text-xs text-gray-500">
            AI generates 6 custom pillars based on your niche description. This replaces existing pillars.
          </p>
          <button onClick={autoFill} disabled={suggesting || !niche?.trim()}
            className="w-full py-2 rounded-lg bg-purple-800/50 hover:bg-purple-700/60 text-purple-300 text-sm font-medium transition-colors disabled:opacity-50">
            {suggesting ? 'Generating pillars…' : '✦ Generate Pillars from Niche'}
          </button>
          {!niche?.trim() && (
            <p className="text-xs text-amber-600">Fill in the Niche field above first</p>
          )}
        </div>
      )}

      {/* Hybrid mode */}
      {mode === 'hybrid' && (
        <div className="space-y-2">
          <div className="flex gap-2">
            <button onClick={suggestAI} disabled={suggesting || !niche?.trim()}
              className="flex-1 py-2 rounded-lg bg-purple-800/40 hover:bg-purple-700/50 text-purple-300 text-xs font-medium transition-colors disabled:opacity-50">
              {suggesting ? '…' : '✦ Suggest ideas'}
            </button>
            <input value={input} onChange={e => setInput(e.target.value)} onKeyDown={handleKey}
              placeholder='Or type & press Enter'
              className="flex-1 bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-1.5 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500" />
            <button onClick={() => { addPillar(input); setInput('') }} disabled={!input.trim()}
              className="px-3 rounded-lg bg-gray-700 hover:bg-gray-600 text-gray-300 text-sm disabled:opacity-40">+</button>
          </div>
          {!niche?.trim() && (
            <p className="text-xs text-amber-600">Fill in the Niche field above to get AI suggestions</p>
          )}
          {suggestions.length > 0 && (
            <div className="p-2 bg-gray-900/40 rounded-lg space-y-1">
              <p className="text-[10px] text-gray-600 uppercase tracking-wider mb-1.5">AI Suggestions — click to add</p>
              <div className="flex flex-wrap gap-1.5">
                {suggestions.map(s => (
                  <button key={s} onClick={() => addPillar(s)}
                    disabled={pillars.includes(s)}
                    className="px-2.5 py-1 text-xs rounded-full border transition-colors
                      disabled:border-gray-700 disabled:text-gray-700 disabled:cursor-default
                      border-purple-700/50 text-purple-300 hover:bg-purple-900/40">
                    {pillars.includes(s) ? '✓ ' : '+ '}{s}
                  </button>
                ))}
              </div>
              <button onClick={() => onChange([...new Set([...pillars, ...suggestions.filter(s => !pillars.includes(s))])])}
                className="text-xs text-purple-400 hover:text-purple-300 underline underline-offset-2 mt-1">
                Add all suggestions
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── AI Setup Modal (step 1: brief → LLM generates config) ────────────────────

function AISetupModal({ onClose, onPrefill }) {
  const [form, setForm] = useState({ name: '', niche_brief: '', language: 'tl' })
  const [loading, setLoading] = useState(false)
  const [error, setError]     = useState('')

  async function generate() {
    if (!form.name.trim() || !form.niche_brief.trim()) return
    setLoading(true); setError('')
    try {
      const r = await fetch(`${API}/api/accounts/auto-setup`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: form.name, niche_brief: form.niche_brief, language: form.language }),
      })
      const d = await r.json()
      if (!r.ok) throw new Error(d.detail || JSON.stringify(d))
      onPrefill({ ...d, name: form.name, language: form.language })
    } catch (e) { setError(e.message) }
    setLoading(false)
  }

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-800 rounded-2xl w-full max-w-md border border-gray-700 shadow-2xl">
        <div className="px-6 py-4 border-b border-gray-700 flex justify-between items-center">
          <div>
            <h2 className="font-bold text-white">AI Account Setup</h2>
            <p className="text-xs text-gray-400 mt-0.5">Gemini generates your full account config automatically</p>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white text-xl leading-none">✕</button>
        </div>

        <div className="p-6 space-y-4">
          <label className="block">
            <span className="text-xs text-gray-400 mb-1.5 block">Account Name</span>
            <input value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
              placeholder="e.g. Palawan Creator PH"
              className="w-full bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500" />
          </label>

          <label className="block">
            <span className="text-xs text-gray-400 mb-1.5 block">Content Language</span>
            <select value={form.language} onChange={e => setForm(f => ({ ...f, language: e.target.value }))}
              className="w-full bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500">
              {LANGUAGES.map(l => <option key={l.value} value={l.value}>{l.label}</option>)}
            </select>
          </label>

          <label className="block">
            <span className="text-xs text-gray-400 mb-1.5 block">Brief Description</span>
            <textarea value={form.niche_brief} onChange={e => setForm(f => ({ ...f, niche_brief: e.target.value }))}
              rows={3}
              placeholder="Describe what this account should focus on. E.g. 'Palawan travel, local food, and community news for Filipino families'"
              className="w-full bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500 resize-none" />
          </label>

          <div className="bg-purple-900/20 border border-purple-700/30 rounded-lg px-3 py-2.5">
            <p className="text-xs text-purple-300">
              AI will generate: niche description, content pillars, master context, script & caption prompts, persona, and TTS voice.
              You can review and edit everything before saving.
            </p>
          </div>

          {error && (
            <div className="bg-red-900/30 border border-red-700/50 rounded-lg px-3 py-2 text-xs text-red-300">{error}</div>
          )}

          <div className="flex gap-3">
            <button onClick={onClose}
              className="flex-1 py-2.5 rounded-lg bg-gray-700 hover:bg-gray-600 text-sm text-gray-300 transition-colors">
              Cancel
            </button>
            <button onClick={generate} disabled={loading || !form.name.trim() || !form.niche_brief.trim()}
              className="flex-1 py-2.5 rounded-lg bg-purple-600 hover:bg-purple-500 text-sm text-white font-semibold transition-colors disabled:opacity-50">
              {loading ? 'Generating…' : '✦ Generate with AI'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Prompts & Pipeline panel (per-account, expandable) ───────────────────────

function PromptsPanel({ account }) {
  const [open, setOpen]       = useState(false)
  const [loaded, setLoaded]   = useState(false)
  const [loading, setLoading] = useState(false)
  const [saving, setSaving]   = useState(false)
  const [regen, setRegen]     = useState(false)
  const [saved, setSaved]     = useState(false)
  const [prompts, setPrompts] = useState({ master_context: '', script_system: '', caption_system: '' })
  const [pipeline, setPipeline] = useState({
    content_style: 'educational', hashtag_style: 'mixed',
    auto_post: false, max_posts_per_day: 4, breaking_news_enabled: false,
  })

  async function load() {
    setLoading(true)
    try {
      const [pr, pl] = await Promise.all([
        fetch(`${API}/api/accounts/${account.id}/prompts`).then(r => r.json()),
        fetch(`${API}/api/accounts/${account.id}/pipeline`).then(r => r.json()),
      ])
      setPrompts({
        master_context: pr.master_context || '',
        script_system:  pr.script_system  || '',
        caption_system: pr.caption_system || '',
      })
      setPipeline(prev => ({ ...prev, ...pl }))
      setLoaded(true)
    } catch {}
    setLoading(false)
  }

  async function save() {
    setSaving(true); setSaved(false)
    try {
      await Promise.all([
        fetch(`${API}/api/accounts/${account.id}/prompts`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(prompts),
        }),
        fetch(`${API}/api/accounts/${account.id}/pipeline`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(pipeline),
        }),
      ])
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    } catch {}
    setSaving(false)
  }

  async function regenerate() {
    setRegen(true)
    try {
      const r = await fetch(`${API}/api/accounts/auto-setup`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: account.name, niche_brief: account.niche || account.name, language: account.language }),
      })
      const d = await r.json()
      if (r.ok) {
        setPrompts({
          master_context: d.master_context  || '',
          script_system:  d.script_prompt   || '',
          caption_system: d.caption_prompt  || '',
        })
      }
    } catch {}
    setRegen(false)
  }

  function toggle() {
    if (!open && !loaded) load()
    setOpen(o => !o)
  }

  const ta = 'w-full mt-1 bg-gray-700/40 border border-gray-600/50 rounded-lg px-2 py-1.5 text-xs text-white placeholder-gray-600 resize-none focus:outline-none focus:border-emerald-500 font-mono leading-relaxed'

  return (
    <div className="border-t border-gray-700/50 pt-3">
      <button onClick={toggle}
        className="flex items-center justify-between w-full text-xs text-gray-400 hover:text-gray-200 transition-colors">
        <span className="font-medium flex items-center gap-1.5">
          <span className="text-purple-400">✦</span> AI Prompts &amp; Pipeline
        </span>
        <span className="text-[10px]">{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <div className="mt-3 space-y-3">
          {loading ? (
            <p className="text-xs text-gray-500 text-center py-3">Loading settings…</p>
          ) : (
            <>
              {/* Prompts */}
              <div>
                <span className="text-[10px] text-gray-500 uppercase tracking-wider">Master Context</span>
                <textarea value={prompts.master_context}
                  onChange={e => setPrompts(p => ({ ...p, master_context: e.target.value }))}
                  rows={3} placeholder="Leave blank to use account defaults"
                  className={ta} />
              </div>
              <div>
                <span className="text-[10px] text-gray-500 uppercase tracking-wider">Script System Prompt</span>
                <textarea value={prompts.script_system}
                  onChange={e => setPrompts(p => ({ ...p, script_system: e.target.value }))}
                  rows={3} placeholder="Leave blank to use account defaults"
                  className={ta} />
              </div>
              <div>
                <span className="text-[10px] text-gray-500 uppercase tracking-wider">Caption System Prompt</span>
                <textarea value={prompts.caption_system}
                  onChange={e => setPrompts(p => ({ ...p, caption_system: e.target.value }))}
                  rows={3} placeholder="Leave blank to use account defaults"
                  className={ta} />
              </div>

              {/* Pipeline */}
              <div className="border-t border-gray-700/40 pt-3 space-y-2.5">
                <span className="text-[10px] text-gray-500 uppercase tracking-wider">Pipeline Settings</span>

                <div className="grid grid-cols-2 gap-2">
                  <label className="block">
                    <span className="text-[10px] text-gray-500 mb-1 block">Content Style</span>
                    <select value={pipeline.content_style || 'educational'}
                      onChange={e => setPipeline(p => ({ ...p, content_style: e.target.value }))}
                      className="w-full bg-gray-700/40 border border-gray-600/50 rounded-lg px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500">
                      <option value="educational">Educational</option>
                      <option value="entertaining">Entertaining</option>
                      <option value="news">News</option>
                      <option value="inspirational">Inspirational</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-[10px] text-gray-500 mb-1 block">Hashtag Style</span>
                    <select value={pipeline.hashtag_style || 'mixed'}
                      onChange={e => setPipeline(p => ({ ...p, hashtag_style: e.target.value }))}
                      className="w-full bg-gray-700/40 border border-gray-600/50 rounded-lg px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500">
                      <option value="minimal">Minimal (5–10)</option>
                      <option value="mixed">Mixed (15–20)</option>
                      <option value="maximal">Maximal (25–30)</option>
                    </select>
                  </label>
                </div>

                <div className="flex flex-wrap gap-4">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input type="checkbox" checked={!!pipeline.auto_post}
                      onChange={e => setPipeline(p => ({ ...p, auto_post: e.target.checked }))}
                      className="w-3 h-3 accent-emerald-500" />
                    <span className="text-xs text-gray-400">Auto-post to Instagram</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input type="checkbox" checked={!!pipeline.breaking_news_enabled}
                      onChange={e => setPipeline(p => ({ ...p, breaking_news_enabled: e.target.checked }))}
                      className="w-3 h-3 accent-emerald-500" />
                    <span className="text-xs text-gray-400">Breaking news alerts</span>
                  </label>
                </div>

                <label className="block">
                  <span className="text-[10px] text-gray-500 mb-1 block">Max Posts per Day</span>
                  <input type="number" min={1} max={20} value={pipeline.max_posts_per_day || 4}
                    onChange={e => setPipeline(p => ({ ...p, max_posts_per_day: Math.max(1, parseInt(e.target.value) || 4) }))}
                    className="w-20 bg-gray-700/40 border border-gray-600/50 rounded-lg px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500" />
                </label>
              </div>

              {/* Action buttons */}
              <div className="flex gap-2 pt-1">
                <button onClick={regenerate} disabled={regen}
                  className="flex-1 py-1.5 rounded-lg bg-purple-900/50 hover:bg-purple-800/60 text-purple-300 text-xs font-medium transition-colors disabled:opacity-50">
                  {regen ? 'Regenerating…' : '✦ Regenerate with AI'}
                </button>
                <button onClick={save} disabled={saving}
                  className="flex-1 py-1.5 rounded-lg bg-emerald-800/50 hover:bg-emerald-700/60 text-emerald-300 text-xs font-medium transition-colors disabled:opacity-50">
                  {saving ? 'Saving…' : saved ? '✓ Saved' : 'Save Changes'}
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  )
}

// ── Account card ──────────────────────────────────────────────────────────────

function AccountCard({ account, isActive, onEdit, onDelete, onConnect, onSwitch }) {
  const [igStatus, setIgStatus] = useState(null)
  const [checking, setChecking] = useState(false)

  const langLabel  = LANGUAGES.find(l => l.value === account.language)?.label?.split('(')[0].trim() || account.language
  const voices     = TTS_VOICES[account.language] || TTS_VOICES.en
  const voiceLabel = voices.find(v => v.value === account.tts_voice)?.label?.split('(')[0].trim() || account.tts_voice
  const hasCustomPrompts = account.custom_prompts && Object.values(account.custom_prompts).some(v => v && v.trim())

  async function checkIg() {
    setChecking(true)
    try {
      const r = await fetch(`${API}/api/accounts/${account.id}/instagram`)
      setIgStatus(await r.json())
    } catch { setIgStatus({ valid: false, reason: 'Cannot reach backend' }) }
    setChecking(false)
  }

  async function disconnect() {
    if (!confirm(`Disconnect Instagram from "${account.name}"?`)) return
    await fetch(`${API}/api/accounts/${account.id}/instagram`, { method: 'DELETE' })
    setIgStatus(null)
  }

  return (
    <div className={`bg-gray-800 rounded-xl border p-5 space-y-3 transition-all ${
      isActive ? 'border-emerald-600/60 shadow-emerald-900/20 shadow-lg'
               : account.is_active ? 'border-gray-700' : 'border-gray-700/30 opacity-55'
    }`}>
      {/* Header */}
      <div className="flex items-start gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-1.5 mb-0.5">
            <span className="font-semibold text-white">{account.name}</span>
            {account.id === 1 && <Badge color="blue">Default</Badge>}
            {isActive
              ? <Badge color="green">Active Session</Badge>
              : <Badge color={account.is_active ? 'gray' : 'gray'}>{account.is_active ? 'Active' : 'Paused'}</Badge>
            }
            {hasCustomPrompts && <Badge color="purple">Custom AI</Badge>}
          </div>
          <span className="text-xs font-mono text-gray-500">slug: {account.slug}</span>
        </div>

        <div className="flex gap-1.5 shrink-0 flex-wrap justify-end">
          {!isActive && (
            <button onClick={() => onSwitch(account.id)}
              className="px-2.5 py-1 rounded-lg bg-emerald-800/50 hover:bg-emerald-700/60 text-emerald-300 text-xs font-semibold transition-colors">
              Use
            </button>
          )}
          <button onClick={() => onEdit(account)}
            className="px-2.5 py-1 rounded-lg bg-gray-700 hover:bg-gray-600 text-gray-300 text-xs transition-colors">
            Edit
          </button>
          {account.id !== 1 && (
            <button onClick={() => onDelete(account)}
              className="px-2.5 py-1 rounded-lg bg-red-900/40 hover:bg-red-800/60 text-red-300 text-xs transition-colors">
              Delete
            </button>
          )}
        </div>
      </div>

      {/* Niche */}
      {account.niche
        ? <p className="text-sm text-gray-400 leading-relaxed">{account.niche}</p>
        : <p className="text-sm text-gray-600 italic">No niche set — click Edit to add one.</p>
      }

      {/* Info badges */}
      <div className="flex flex-wrap gap-1.5">
        <Badge>{langLabel}</Badge>
        <Badge>{voiceLabel}</Badge>
        <Badge>Every {account.interval_min}min</Badge>
        <Badge>{(account.pillars || []).length} pillars</Badge>
      </div>

      {/* Pillars */}
      {(account.pillars || []).length > 0 && (
        <div className="flex flex-wrap gap-1">
          {(account.pillars || []).map(p => (
            <span key={p} className="px-1.5 py-0.5 text-[10px] rounded bg-gray-700/50 text-gray-500">
              {p}
            </span>
          ))}
        </div>
      )}

      {/* Instagram */}
      <div className="border-t border-gray-700/50 pt-3">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-medium text-gray-500">Instagram</span>
          <div className="flex gap-1.5">
            <button onClick={checkIg} disabled={checking}
              className="px-2 py-0.5 rounded bg-gray-700 hover:bg-gray-600 text-gray-300 text-xs transition-colors disabled:opacity-50">
              {checking ? '…' : 'Check'}
            </button>
            <button onClick={() => onConnect(account)}
              className="px-2 py-0.5 rounded bg-emerald-700 hover:bg-emerald-600 text-white text-xs transition-colors">
              Connect
            </button>
            {igStatus?.valid && (
              <button onClick={disconnect}
                className="px-2 py-0.5 rounded bg-red-900/40 hover:bg-red-800/60 text-red-300 text-xs transition-colors">
                Disconnect
              </button>
            )}
          </div>
        </div>
        {igStatus && (
          <div className={`rounded-lg px-3 py-1.5 text-xs ${igStatus.valid ? 'bg-emerald-900/20 text-emerald-400' : 'bg-red-900/20 text-red-400'}`}>
            {igStatus.valid
              ? `@${igStatus.username} · ${igStatus.followers_count?.toLocaleString() ?? '?'} followers · ${igStatus.expires_in_days}d left on token`
              : `Not connected: ${igStatus.reason}`}
          </div>
        )}
      </div>

      {/* AI Prompts & Pipeline (expandable) */}
      <PromptsPanel account={account} />
    </div>
  )
}

// ── Preferences panel ────────────────────────────────────────────────────────

const GOAL_OPTIONS = [
  { id: 'brand_awareness',  label: 'Brand Awareness',   icon: '📢' },
  { id: 'community_growth', label: 'Community Growth',  icon: '👥' },
  { id: 'drive_sales',      label: 'Drive Sales',       icon: '💰' },
  { id: 'lead_generation',  label: 'Lead Generation',   icon: '🎯' },
  { id: 'educate_audience', label: 'Educate Audience',  icon: '📚' },
  { id: 'entertainment',    label: 'Entertainment',     icon: '🎭' },
]

const DAYS  = [['mon','Mon'],['tue','Tue'],['wed','Wed'],['thu','Thu'],['fri','Fri'],['sat','Sat'],['sun','Sun']]
const TIMES = [['morning','Morning\n6–9 AM'],['midday','Midday\n12–2 PM'],['evening','Evening\n6–9 PM'],['night','Night\n9–12 AM']]

function ChipInput({ values, onChange, placeholder }) {
  const [input, setInput] = useState('')
  function add() {
    const t = input.trim()
    if (t && !values.includes(t)) onChange([...values, t])
    setInput('')
  }
  function remove(v) { onChange(values.filter(x => x !== v)) }
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {values.map(v => (
          <span key={v} className="flex items-center gap-1 px-2 py-0.5 bg-gray-700/60 border border-gray-600/40 rounded-full text-xs text-gray-300">
            {v}
            <button onClick={() => remove(v)} className="text-gray-500 hover:text-red-400 ml-0.5">×</button>
          </span>
        ))}
      </div>
      <div className="flex gap-2">
        <input value={input} onChange={e => setInput(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); add() } }}
          placeholder={placeholder}
          className="flex-1 bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-1.5 text-xs text-white placeholder-gray-600 focus:outline-none focus:border-emerald-500" />
        <button onClick={add} disabled={!input.trim()}
          className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 text-gray-300 text-xs rounded-lg disabled:opacity-40">
          Add
        </button>
      </div>
    </div>
  )
}

function Slider({ label, value, onChange, leftLabel, rightLabel, color = 'bg-emerald-500' }) {
  return (
    <div className="space-y-1.5">
      <div className="flex justify-between text-[10px] text-gray-500">
        <span>{leftLabel}</span>
        <span className="text-gray-400 font-medium">{label}: {value}%</span>
        <span>{rightLabel}</span>
      </div>
      <input type="range" min={0} max={100} value={value}
        onChange={e => onChange(parseInt(e.target.value))}
        className="w-full h-1.5 rounded-full appearance-none cursor-pointer
                   bg-gray-700 accent-emerald-500" />
    </div>
  )
}

function SectionLabel({ children }) {
  return <p className="text-[10px] text-gray-500 uppercase tracking-wider font-medium mt-4 mb-2 first:mt-0">{children}</p>
}

function PreferencesPanel({ prefs, setPrefs, pillars }) {
  function setTa(field, val) {
    setPrefs(p => ({ ...p, target_audience: { ...p.target_audience, [field]: val } }))
  }
  function setSched(field, val) {
    setPrefs(p => ({ ...p, posting_schedule: { ...p.posting_schedule, [field]: val } }))
  }
  function setTone(field, val) {
    setPrefs(p => ({ ...p, brand_tone: { ...p.brand_tone, [field]: val } }))
  }
  function setVs(field, val) {
    setPrefs(p => ({ ...p, video_style: { ...p.video_style, [field]: val } }))
  }
  function toggleGoal(id) {
    setPrefs(p => ({
      ...p,
      content_goals: p.content_goals.includes(id)
        ? p.content_goals.filter(x => x !== id)
        : [...p.content_goals, id],
    }))
  }
  function toggleDay(d) {
    const days = prefs.posting_schedule?.days || []
    setSched('days', days.includes(d) ? days.filter(x => x !== d) : [...days, d])
  }
  function toggleTime(t) {
    const times = prefs.posting_schedule?.times || []
    setSched('times', times.includes(t) ? times.filter(x => x !== t) : [...times, t])
  }

  const ta    = prefs.target_audience    || {}
  const sched = prefs.posting_schedule   || {}
  const tone  = prefs.brand_tone         || {}
  const vs    = prefs.video_style        || {}

  const inputCls = 'w-full bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-1.5 text-xs text-white placeholder-gray-600 focus:outline-none focus:border-emerald-500'

  return (
    <div className="space-y-1">
      {/* ── Content Goals ── */}
      <SectionLabel>Content Goals</SectionLabel>
      <div className="grid grid-cols-2 gap-2">
        {GOAL_OPTIONS.map(g => {
          const active = prefs.content_goals?.includes(g.id)
          return (
            <button key={g.id} onClick={() => toggleGoal(g.id)}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border text-left transition-all text-xs ${
                active
                  ? 'bg-emerald-900/30 border-emerald-600/50 text-emerald-300'
                  : 'bg-gray-700/40 border-gray-600/40 text-gray-400 hover:border-gray-500'
              }`}>
              <span>{g.icon}</span>
              <span className="font-medium">{g.label}</span>
              {active && <span className="ml-auto text-emerald-500">✓</span>}
            </button>
          )
        })}
      </div>

      {/* ── Target Audience ── */}
      <SectionLabel>Target Audience</SectionLabel>
      <div className="grid grid-cols-2 gap-3 mb-2">
        <label className="block">
          <span className="text-[10px] text-gray-500 mb-1 block">Age Min</span>
          <input type="number" min={13} max={99} value={ta.age_min || 18}
            onChange={e => setTa('age_min', parseInt(e.target.value) || 18)}
            className={inputCls} />
        </label>
        <label className="block">
          <span className="text-[10px] text-gray-500 mb-1 block">Age Max</span>
          <input type="number" min={13} max={99} value={ta.age_max || 45}
            onChange={e => setTa('age_max', parseInt(e.target.value) || 45)}
            className={inputCls} />
        </label>
      </div>
      <label className="block mb-2">
        <span className="text-[10px] text-gray-500 mb-1.5 block">Target Locations</span>
        <ChipInput
          values={ta.locations || []}
          onChange={v => setTa('locations', v)}
          placeholder="e.g. Philippines, UAE, Canada…" />
      </label>
      <label className="block">
        <span className="text-[10px] text-gray-500 mb-1.5 block">Interests / Topics</span>
        <ChipInput
          values={ta.interests || []}
          onChange={v => setTa('interests', v)}
          placeholder="e.g. cooking, OFW life, travel…" />
      </label>

      {/* ── Posting Schedule ── */}
      <SectionLabel>Best Posting Days</SectionLabel>
      <div className="flex flex-wrap gap-1.5">
        {DAYS.map(([id, label]) => {
          const active = (sched.days || []).includes(id)
          return (
            <button key={id} onClick={() => toggleDay(id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                active
                  ? 'bg-blue-900/40 border-blue-600/50 text-blue-300'
                  : 'bg-gray-700/40 border-gray-600/40 text-gray-500 hover:border-gray-500'
              }`}>
              {label}
            </button>
          )
        })}
      </div>

      <SectionLabel>Best Posting Times</SectionLabel>
      <div className="grid grid-cols-2 gap-1.5">
        {TIMES.map(([id, label]) => {
          const active = (sched.times || []).includes(id)
          return (
            <button key={id} onClick={() => toggleTime(id)}
              className={`px-3 py-2 rounded-lg text-[10px] font-medium border text-center transition-colors whitespace-pre-line ${
                active
                  ? 'bg-blue-900/40 border-blue-600/50 text-blue-300'
                  : 'bg-gray-700/40 border-gray-600/40 text-gray-500 hover:border-gray-500'
              }`}>
              {label}
            </button>
          )
        })}
      </div>

      {/* ── Brand Tone ── */}
      <SectionLabel>Brand Tone</SectionLabel>
      <div className="space-y-3">
        <Slider label="Formality"  value={tone.formality ?? 40}
          onChange={v => setTone('formality', v)}
          leftLabel="Casual" rightLabel="Professional" />
        <Slider label="Energy" value={tone.energy ?? 60}
          onChange={v => setTone('energy', v)}
          leftLabel="Calm" rightLabel="Energetic" />
      </div>

      {/* ── Video Style ── */}
      <SectionLabel>Video Style Preference</SectionLabel>
      <div className="space-y-3">
        <div>
          <span className="text-[10px] text-gray-500 mb-1.5 block">Preferred Visuals</span>
          <div className="flex gap-2">
            {[['clips','🎬 Stock Clips'],['mix','🔀 Mix'],['images','🖼 AI Images']].map(([v,label]) => (
              <button key={v} onClick={() => setVs('prefer', v)}
                className={`flex-1 py-2 rounded-lg text-xs border transition-colors text-center ${
                  vs.prefer === v
                    ? 'bg-purple-900/40 border-purple-600/50 text-purple-300'
                    : 'bg-gray-700/40 border-gray-600/40 text-gray-500 hover:border-gray-500'
                }`}>
                {label}
              </button>
            ))}
          </div>
        </div>
        <div>
          <span className="text-[10px] text-gray-500 mb-1.5 block">Subtitle Style</span>
          <div className="flex gap-2">
            {[['bold','Bold'],['minimal','Minimal'],['none','None']].map(([v,label]) => (
              <button key={v} onClick={() => setVs('subtitle_style', v)}
                className={`flex-1 py-2 rounded-lg text-xs border transition-colors text-center ${
                  vs.subtitle_style === v
                    ? 'bg-orange-900/40 border-orange-600/50 text-orange-300'
                    : 'bg-gray-700/40 border-gray-600/40 text-gray-500 hover:border-gray-500'
                }`}>
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* ── Pillar Weights ── */}
      {pillars?.length > 0 && (
        <>
          <SectionLabel>Pillar Posting Frequency</SectionLabel>
          <p className="text-[10px] text-gray-600 mb-2">
            Adjust how often each pillar appears in the rotation. Higher = more frequent.
          </p>
          <div className="space-y-2">
            {pillars.map(p => {
              const w = prefs.pillar_weights?.[p] ?? 5
              return (
                <div key={p} className="flex items-center gap-3">
                  <span className="text-xs text-gray-400 w-32 truncate shrink-0">{p}</span>
                  <input type="range" min={1} max={10} value={w}
                    onChange={e => setPrefs(pr => ({ ...pr, pillar_weights: { ...pr.pillar_weights, [p]: parseInt(e.target.value) } }))}
                    className="flex-1 h-1.5 rounded-full appearance-none cursor-pointer accent-emerald-500" />
                  <span className="text-[10px] text-gray-500 w-4 text-right">{w}</span>
                </div>
              )
            })}
          </div>
        </>
      )}
    </div>
  )
}

// ── Account create / edit modal ───────────────────────────────────────────────

const BLANK = {
  slug: '', name: '', niche: '', language: 'tl',
  tts_voice: 'fil-PH-BlessicaNeural', pillars: [],
  persona: '', interval_min: 90,
}

function AccountModal({ account, prefill, onClose, onSaved }) {
  const isNew = !account?.id

  const [tab, setTab] = useState('settings')
  const [form, setForm] = useState(() => {
    if (prefill) {
      return {
        slug:         '',
        name:         prefill.name || '',
        niche:        prefill.niche || '',
        language:     prefill.language || 'tl',
        tts_voice:    prefill.tts_voice || DEFAULT_VOICE[prefill.language || 'tl'] || 'fil-PH-BlessicaNeural',
        pillars:      prefill.pillars?.length ? prefill.pillars : [],
        persona:      prefill.persona || '',
        interval_min: 90,
      }
    }
    if (isNew) return { ...BLANK }
    return {
      slug:         account.slug,
      name:         account.name,
      niche:        account.niche || '',
      language:     account.language || 'tl',
      tts_voice:    account.tts_voice || 'fil-PH-BlessicaNeural',
      pillars:      account.pillars || [],
      persona:      account.persona || '',
      interval_min: account.interval_min || 90,
    }
  })

  const [prompts, setPrompts] = useState(() => ({
    master_context: prefill?.master_context  || '',
    script_system:  prefill?.script_prompt   || '',
    caption_system: prefill?.caption_prompt  || '',
  }))

  const [pipeline, setPipeline] = useState({
    content_style: 'educational', hashtag_style: 'mixed',
    auto_post: false, max_posts_per_day: 4, breaking_news_enabled: false,
  })

  const _prefsDefault = {
    content_goals: [],
    target_audience: { age_min: 18, age_max: 45, locations: [], interests: [] },
    posting_schedule: { days: ['mon','tue','wed','thu','fri'], times: ['morning','evening'] },
    brand_tone: { formality: 40, energy: 60 },
    video_style: { prefer: 'mix', subtitle_style: 'bold' },
    pillar_weights: {},
  }
  const [prefs, setPrefs] = useState(_prefsDefault)

  // Load existing pipeline/prefs when editing an account
  useEffect(() => {
    if (!account?.id) return
    fetch(`${API}/api/accounts/${account.id}/pipeline`)
      .then(r => r.json())
      .then(d => {
        setPipeline(prev => ({ ...prev,
          content_style: d.content_style || 'educational',
          hashtag_style: d.hashtag_style || 'mixed',
          auto_post: !!d.auto_post,
          max_posts_per_day: d.max_posts_per_day || 4,
          breaking_news_enabled: !!d.breaking_news_enabled,
        }))
        setPrefs({
          content_goals:    d.content_goals    || [],
          target_audience:  d.target_audience  || _prefsDefault.target_audience,
          posting_schedule: d.posting_schedule || _prefsDefault.posting_schedule,
          brand_tone:       d.brand_tone       || _prefsDefault.brand_tone,
          video_style:      d.video_style      || _prefsDefault.video_style,
          pillar_weights:   d.pillar_weights   || {},
        })
      })
      .catch(() => {})
  }, [account?.id])

  const [saving, setSaving]                 = useState(false)
  const [error, setError]                   = useState('')
  const [showNichePicker, setShowNichePicker] = useState(false)
  const [nicheSuggestions, setNicheSuggestions] = useState([])
  const [newNiche, setNewNiche]             = useState('')
  const [savingNiche, setSavingNiche]       = useState(false)

  const voices = TTS_VOICES[form.language] || TTS_VOICES.tl

  function setLanguage(lang) {
    const dv = DEFAULT_VOICE[lang] || (TTS_VOICES[lang]?.[0]?.value || '')
    setForm(f => ({ ...f, language: lang, tts_voice: dv }))
  }

  async function loadExistingNiches() {
    try {
      const r = await fetch(`${API}/api/niche/history`)
      const d = await r.json()
      const existing = (Array.isArray(d) ? d : d.niches || []).map(n => n.name || n).filter(Boolean)
      setNicheSuggestions([...new Set([...NICHE_SUGGESTIONS, ...existing])])
    } catch {
      setNicheSuggestions(NICHE_SUGGESTIONS)
    }
    setShowNichePicker(true)
  }

  async function saveNewNiche() {
    if (!newNiche.trim()) return
    setSavingNiche(true)
    try {
      await fetch(`${API}/api/niche/`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: newNiche.trim(), description: '' }),
      })
      setForm(f => ({ ...f, niche: newNiche.trim() }))
      setNewNiche('')
      setShowNichePicker(false)
    } catch {}
    setSavingNiche(false)
  }

  async function save() {
    setError(''); setSaving(true)
    try {
      const slug   = form.slug || form.name.toLowerCase().replace(/\s+/g, '_').replace(/[^a-z0-9_]/g, '') || `account_${Date.now()}`
      const url    = isNew ? `${API}/api/accounts` : `${API}/api/accounts/${account.id}`
      const method = isNew ? 'POST' : 'PATCH'
      const body   = isNew
        ? { ...form, slug }
        : { name: form.name, niche: form.niche, language: form.language,
            tts_voice: form.tts_voice, pillars: form.pillars,
            persona: form.persona, interval_min: form.interval_min }

      const r    = await fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      const data = await r.json()
      if (!r.ok) throw new Error(data.detail || JSON.stringify(data))

      const accountId = data.id || account?.id
      // Save prompts if any were set
      if (accountId && (prompts.master_context || prompts.script_system || prompts.caption_system)) {
        await fetch(`${API}/api/accounts/${accountId}/prompts`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(prompts),
        })
      }
      // Save pipeline + advanced prefs (always for new accounts, plus for edits too)
      if (accountId) {
        const pipelinePayload = isNew
          ? { ...pipeline, ...prefs }
          : prefs  // on edit, only save prefs (basic pipeline saved via PromptsPanel)
        await fetch(`${API}/api/accounts/${accountId}/pipeline`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(pipelinePayload),
        })
      }

      onSaved()
    } catch (e) {
      setError(e.message)
    }
    setSaving(false)
  }

  const inputCls = 'w-full bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500'
  const taCls    = `${inputCls} resize-none`

  const hasPrefill = !!prefill

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-800 rounded-2xl w-full max-w-lg max-h-[92vh] overflow-y-auto border border-gray-700 shadow-2xl">
        {/* Header */}
        <div className="sticky top-0 bg-gray-800 px-6 py-4 border-b border-gray-700 flex justify-between items-center z-10">
          <div>
            <h2 className="text-lg font-bold text-white">
              {isNew ? (hasPrefill ? 'Review AI-Generated Account' : 'New Account') : `Edit: ${account.name}`}
            </h2>
            {hasPrefill && <p className="text-xs text-purple-400 mt-0.5">AI has pre-filled all settings — review and adjust</p>}
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white text-xl leading-none">✕</button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-gray-700">
          {[['settings', 'Settings'], ['preferences', '✦ Preferences'], ['prompts', 'AI Prompts']].map(([t, label]) => (
            <button key={t} onClick={() => setTab(t)}
              className={`flex-1 py-2.5 text-xs font-medium transition-colors ${
                tab === t ? 'text-emerald-400 border-b-2 border-emerald-400' : 'text-gray-400 hover:text-gray-200'
              }`}>
              {label}
            </button>
          ))}
        </div>

        <div className="p-6 space-y-5">

          {/* ── Settings tab ── */}
          {tab === 'settings' && (
            <>
              {isNew && (
                <label className="block">
                  <span className="text-xs text-gray-400 mb-1.5 block">Slug <span className="text-gray-600">(unique ID, auto-generated if blank)</span></span>
                  <input value={form.slug}
                    onChange={e => setForm(f => ({ ...f, slug: e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '') }))}
                    placeholder="auto-generated from name"
                    className={inputCls} />
                </label>
              )}

              <label className="block">
                <span className="text-xs text-gray-400 mb-1.5 block">Account Name</span>
                <input value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                  placeholder="e.g. Palawan Creator PH"
                  className={inputCls} />
              </label>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-xs text-gray-400">Niche / Content Focus</span>
                  <button onClick={loadExistingNiches}
                    className="text-xs text-emerald-400 hover:text-emerald-300 underline underline-offset-2">
                    Browse / Create Niche
                  </button>
                </div>
                <textarea value={form.niche} onChange={e => setForm(f => ({ ...f, niche: e.target.value }))}
                  rows={2}
                  placeholder="Describe what this account posts about. Be specific — this shapes all AI content."
                  className={taCls} />

                {showNichePicker && (
                  <div className="mt-2 bg-gray-900 border border-gray-700 rounded-xl p-3 space-y-3">
                    <p className="text-xs text-gray-400 font-medium">Select a niche or create a new one:</p>
                    <div className="max-h-40 overflow-y-auto space-y-1">
                      {nicheSuggestions.map((n, i) => (
                        <button key={i} onClick={() => { setForm(f => ({ ...f, niche: n })); setShowNichePicker(false) }}
                          className="w-full text-left px-3 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 text-xs text-gray-300 transition-colors">
                          {n.length > 90 ? n.slice(0, 90) + '…' : n}
                        </button>
                      ))}
                    </div>
                    <div className="border-t border-gray-700/60 pt-3">
                      <p className="text-xs text-gray-500 mb-1.5">Create & save a new niche:</p>
                      <div className="flex gap-2">
                        <input value={newNiche} onChange={e => setNewNiche(e.target.value)}
                          placeholder="Type a new niche description…"
                          className="flex-1 bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-1.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-emerald-500" />
                        <button onClick={saveNewNiche} disabled={savingNiche || !newNiche.trim()}
                          className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium disabled:opacity-50">
                          {savingNiche ? '…' : 'Save'}
                        </button>
                      </div>
                    </div>
                    <button onClick={() => setShowNichePicker(false)} className="text-xs text-gray-500 hover:text-gray-300">Cancel</button>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="text-xs text-gray-400 mb-1.5 block">Language</span>
                  <select value={form.language} onChange={e => setLanguage(e.target.value)}
                    className={inputCls}>
                    {LANGUAGES.map(l => <option key={l.value} value={l.value}>{l.label}</option>)}
                  </select>
                </label>
                <label className="block">
                  <span className="text-xs text-gray-400 mb-1.5 block">TTS Voice</span>
                  <select value={form.tts_voice} onChange={e => setForm(f => ({ ...f, tts_voice: e.target.value }))}
                    className={inputCls}>
                    {voices.map(v => <option key={v.value} value={v.value}>{v.label}</option>)}
                  </select>
                </label>
              </div>

              <label className="block">
                <span className="text-xs text-gray-400 mb-1.5 block">Posting Interval (minutes between posts)</span>
                <input type="number" min={30} step={15} value={form.interval_min}
                  onChange={e => setForm(f => ({ ...f, interval_min: Math.max(30, parseInt(e.target.value) || 90) }))}
                  className={inputCls} />
              </label>

              <div>
                <span className="text-xs text-gray-400 mb-2 block">Content Pillars</span>
                <PillarEditor
                  pillars={form.pillars}
                  onChange={pillars => setForm(f => ({ ...f, pillars }))}
                  niche={form.niche}
                  language={form.language}
                />
              </div>

              <label className="block">
                <span className="text-xs text-gray-400 mb-1.5 block">
                  Extra Persona Notes <span className="text-gray-600">(optional)</span>
                </span>
                <textarea value={form.persona} onChange={e => setForm(f => ({ ...f, persona: e.target.value }))}
                  rows={2}
                  placeholder="e.g. Always mention eco-friendly tips. Use a warm, encouraging tone."
                  className={taCls} />
              </label>
            </>
          )}

          {/* ── Preferences tab ── */}
          {tab === 'preferences' && (
            <PreferencesPanel prefs={prefs} setPrefs={setPrefs} pillars={form.pillars} />
          )}

          {/* ── AI Prompts & Pipeline tab ── */}
          {tab === 'prompts' && (
            <>
              {hasPrefill && (
                <div className="bg-purple-900/20 border border-purple-700/30 rounded-lg px-3 py-2.5">
                  <p className="text-xs text-purple-300">
                    These prompts were generated by AI based on your description. Edit them to further customize how content is created for this account.
                  </p>
                </div>
              )}

              <div className="space-y-4">
                <label className="block">
                  <span className="text-xs text-gray-400 mb-1.5 block">Master Context</span>
                  <p className="text-[10px] text-gray-600 mb-1.5">Global context injected into all AI calls for this account.</p>
                  <textarea value={prompts.master_context}
                    onChange={e => setPrompts(p => ({ ...p, master_context: e.target.value }))}
                    rows={4} placeholder="Leave blank to use account defaults"
                    className="w-full bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500 resize-none font-mono" />
                </label>

                <label className="block">
                  <span className="text-xs text-gray-400 mb-1.5 block">Script System Prompt</span>
                  <p className="text-[10px] text-gray-600 mb-1.5">Controls how video/reel scripts are written.</p>
                  <textarea value={prompts.script_system}
                    onChange={e => setPrompts(p => ({ ...p, script_system: e.target.value }))}
                    rows={4} placeholder="Leave blank to use account defaults"
                    className="w-full bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500 resize-none font-mono" />
                </label>

                <label className="block">
                  <span className="text-xs text-gray-400 mb-1.5 block">Caption System Prompt</span>
                  <p className="text-[10px] text-gray-600 mb-1.5">Controls how Instagram captions and hashtags are written.</p>
                  <textarea value={prompts.caption_system}
                    onChange={e => setPrompts(p => ({ ...p, caption_system: e.target.value }))}
                    rows={4} placeholder="Leave blank to use account defaults"
                    className="w-full bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500 resize-none font-mono" />
                </label>
              </div>

              <div className="border-t border-gray-700/50 pt-4 space-y-3">
                <span className="text-xs text-gray-400 font-medium block">Pipeline Settings</span>

                <div className="grid grid-cols-2 gap-3">
                  <label className="block">
                    <span className="text-xs text-gray-500 mb-1.5 block">Content Style</span>
                    <select value={pipeline.content_style}
                      onChange={e => setPipeline(p => ({ ...p, content_style: e.target.value }))}
                      className={inputCls}>
                      <option value="educational">Educational</option>
                      <option value="entertaining">Entertaining</option>
                      <option value="news">News</option>
                      <option value="inspirational">Inspirational</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-xs text-gray-500 mb-1.5 block">Hashtag Style</span>
                    <select value={pipeline.hashtag_style}
                      onChange={e => setPipeline(p => ({ ...p, hashtag_style: e.target.value }))}
                      className={inputCls}>
                      <option value="minimal">Minimal (5–10)</option>
                      <option value="mixed">Mixed (15–20)</option>
                      <option value="maximal">Maximal (25–30)</option>
                    </select>
                  </label>
                </div>

                <div className="flex gap-6">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input type="checkbox" checked={pipeline.auto_post}
                      onChange={e => setPipeline(p => ({ ...p, auto_post: e.target.checked }))}
                      className="w-3.5 h-3.5 accent-emerald-500" />
                    <span className="text-sm text-gray-400">Auto-post to Instagram</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input type="checkbox" checked={pipeline.breaking_news_enabled}
                      onChange={e => setPipeline(p => ({ ...p, breaking_news_enabled: e.target.checked }))}
                      className="w-3.5 h-3.5 accent-emerald-500" />
                    <span className="text-sm text-gray-400">Breaking news alerts</span>
                  </label>
                </div>

                <label className="block">
                  <span className="text-xs text-gray-500 mb-1.5 block">Max Posts per Day</span>
                  <input type="number" min={1} max={20} value={pipeline.max_posts_per_day}
                    onChange={e => setPipeline(p => ({ ...p, max_posts_per_day: Math.max(1, parseInt(e.target.value) || 4) }))}
                    className="w-24 bg-gray-700/60 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500" />
                </label>
              </div>
            </>
          )}

          {error && (
            <div className="bg-red-900/30 border border-red-700/50 rounded-lg px-3 py-2 text-xs text-red-300">
              {error}
            </div>
          )}

          <div className="flex gap-3 pt-1">
            <button onClick={onClose}
              className="flex-1 py-2.5 rounded-lg bg-gray-700 hover:bg-gray-600 text-sm text-gray-300 transition-colors">
              Cancel
            </button>
            <button onClick={save} disabled={saving || !form.name.trim()}
              className="flex-1 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-sm text-white font-semibold transition-colors disabled:opacity-50">
              {saving ? 'Saving…' : isNew ? 'Create Account' : 'Save Changes'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Instagram connect modal ───────────────────────────────────────────────────

function ConnectModal({ account, onClose, onDone }) {
  const [token, setToken]   = useState('')
  const [busy, setBusy]     = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError]   = useState('')

  async function openOAuth() {
    try {
      const r = await fetch(`${API}/api/accounts/${account.id}/auth/url`)
      const d = await r.json()
      if (d.url) window.open(d.url, '_blank', 'width=620,height=700,noopener')
      else setError(d.detail || 'Could not get auth URL')
    } catch (e) { setError(e.message) }
  }

  async function exchangeToken() {
    if (!token.trim()) return
    setBusy(true); setError('')
    try {
      const r = await fetch(`${API}/api/accounts/auth/exchange-token`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ short_lived_token: token.trim(), account_id: account.id }),
      })
      const d = await r.json()
      if (!r.ok) throw new Error(d.detail || JSON.stringify(d))
      setResult(d)
    } catch (e) { setError(e.message) }
    setBusy(false)
  }

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-800 rounded-2xl w-full max-w-md border border-gray-700 shadow-2xl">
        <div className="px-6 py-4 border-b border-gray-700 flex justify-between items-center">
          <div>
            <h2 className="font-bold text-white">Connect Instagram</h2>
            <p className="text-xs text-gray-400 mt-0.5">{account.name}</p>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white text-xl">✕</button>
        </div>

        <div className="p-6 space-y-5">
          {result ? (
            <div className="text-center space-y-4 py-2">
              <div className="text-4xl">✓</div>
              <div>
                <p className="text-emerald-400 font-semibold text-lg">Connected!</p>
                <p className="text-gray-400 text-sm mt-1">@{result.username} is now linked to {result.account_name}.</p>
              </div>
              <button onClick={onDone}
                className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm transition-colors">
                Done
              </button>
            </div>
          ) : (
            <>
              <div className="space-y-2">
                <p className="text-sm font-medium text-gray-200">Option A — Facebook OAuth</p>
                <p className="text-xs text-gray-500 leading-relaxed">
                  Opens a Facebook login in a new window. Requires an Instagram Business or Creator account connected to a Facebook Page.
                </p>
                <button onClick={openOAuth}
                  className="w-full py-2.5 rounded-xl bg-[#1877F2] hover:bg-[#166FE5] text-white text-sm font-medium transition-colors">
                  Open Facebook Login
                </button>
              </div>

              <div className="flex items-center gap-3">
                <div className="flex-1 h-px bg-gray-700" />
                <span className="text-xs text-gray-600">or</span>
                <div className="flex-1 h-px bg-gray-700" />
              </div>

              <div className="space-y-2">
                <p className="text-sm font-medium text-gray-200">Option B — Paste Token</p>
                <p className="text-xs text-gray-500 leading-relaxed">
                  Get a short-lived token from <span className="text-gray-300">developers.facebook.com → Graph API Explorer</span> and paste it here.
                </p>
                <input value={token} onChange={e => setToken(e.target.value)}
                  placeholder="EAAxxxxxxxx…"
                  className="w-full bg-gray-700/60 border border-gray-600 rounded-xl px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-emerald-500 font-mono" />
                <button onClick={exchangeToken} disabled={busy || !token.trim()}
                  className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium transition-colors disabled:opacity-50">
                  {busy ? 'Connecting…' : 'Exchange & Connect'}
                </button>
              </div>

              {error && (
                <div className="bg-red-900/30 border border-red-700/50 rounded-lg px-3 py-2 text-xs text-red-300">{error}</div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function AccountsPage() {
  const { active, switchTo, reload: ctxReload } = useAccount()

  const [accounts, setAccounts]         = useState([])
  const [loading, setLoading]           = useState(true)
  const [apiError, setApiError]         = useState('')
  const [editTarget, setEditTarget]     = useState(null)
  const [connectTarget, setConnectTarget] = useState(null)
  const [showNew, setShowNew]           = useState(false)
  const [showAISetup, setShowAISetup]   = useState(false)
  const [aiPrefill, setAiPrefill]       = useState(null)

  async function load() {
    setLoading(true); setApiError('')
    try {
      const r = await fetch(`${API}/api/accounts`)
      if (!r.ok) throw new Error(`Server returned ${r.status}`)
      const d = await r.json()
      setAccounts(d.accounts || [])
    } catch (e) { setApiError(e.message) }
    setLoading(false)
  }

  useEffect(() => { load() }, [])

  async function handleDelete(account) {
    if (!confirm(`Delete account "${account.name}"? All its scheduled topics will also be removed.`)) return
    try {
      await fetch(`${API}/api/accounts/${account.id}`, { method: 'DELETE' })
      load(); ctxReload()
    } catch (e) { alert('Delete failed: ' + e.message) }
  }

  function handleSwitch(id) {
    switchTo(id)
  }

  function onSaved() {
    setShowNew(false); setEditTarget(null); setAiPrefill(null)
    load(); ctxReload()
  }

  function closeModals() {
    setShowNew(false); setEditTarget(null)
    setConnectTarget(null); setShowAISetup(false); setAiPrefill(null)
  }

  function handleAIPrefill(data) {
    setShowAISetup(false)
    setAiPrefill(data)
    setShowNew(true)
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Page header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Accounts</h1>
          <p className="text-sm text-gray-400 mt-1 max-w-xl">
            Manage multiple Instagram accounts with separate niches, languages, AI prompts, and pipeline settings.
            Switch between accounts using the sidebar or the Use button below.
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <button onClick={() => setShowAISetup(true)}
            className="px-4 py-2 bg-purple-700 hover:bg-purple-600 text-white text-sm font-semibold rounded-lg transition-colors">
            ✦ AI Setup
          </button>
          <button onClick={() => { setAiPrefill(null); setShowNew(true) }}
            className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold rounded-lg transition-colors">
            + Manual
          </button>
        </div>
      </div>

      {/* Error state */}
      {apiError && (
        <div className="bg-red-900/30 border border-red-700/50 rounded-xl px-4 py-3 flex items-center gap-3">
          <span className="text-red-300 text-sm">Could not load accounts: {apiError}</span>
          <button onClick={load} className="text-xs text-red-400 underline hover:no-underline">Retry</button>
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="text-center py-16 text-gray-500">Loading accounts…</div>
      )}

      {/* Account grid */}
      {!loading && !apiError && (
        <div className="grid gap-4 sm:grid-cols-2">
          {accounts.map(a => (
            <AccountCard
              key={a.id}
              account={a}
              isActive={a.id === active?.id}
              onEdit={a => setEditTarget(a)}
              onDelete={handleDelete}
              onConnect={a => setConnectTarget(a)}
              onSwitch={handleSwitch}
            />
          ))}
          {accounts.length === 0 && (
            <div className="col-span-2 text-center py-16 space-y-3">
              <p className="text-gray-500">No accounts yet.</p>
              <div className="flex gap-3 justify-center">
                <button onClick={() => setShowAISetup(true)}
                  className="px-5 py-2 bg-purple-700 hover:bg-purple-600 text-white text-sm rounded-lg">
                  ✦ Create with AI
                </button>
                <button onClick={() => setShowNew(true)}
                  className="px-5 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-sm rounded-lg">
                  Create manually
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Info box */}
      <div className="bg-gray-800/40 border border-gray-700/50 rounded-xl p-4">
        <p className="text-xs font-semibold text-gray-400 mb-2">How multi-account works</p>
        <ul className="text-xs text-gray-500 space-y-1 list-disc list-inside leading-relaxed">
          <li>Use "AI Setup" to have Gemini generate a full account config from a brief description.</li>
          <li>Each account has its own niche, language, TTS voice, pillars, AI prompts, and pipeline settings.</li>
          <li>Click "Use" on any card or use the sidebar switcher to change the active session.</li>
          <li>Expand "AI Prompts & Pipeline" on any card to edit or regenerate its AI settings.</li>
          <li>Topics, media, and analytics are stored separately per account — no mixing.</li>
        </ul>
      </div>

      {/* Modals */}
      {showAISetup && (
        <AISetupModal onClose={() => setShowAISetup(false)} onPrefill={handleAIPrefill} />
      )}
      {(showNew || editTarget) && (
        <AccountModal
          account={editTarget}
          prefill={showNew && !editTarget ? aiPrefill : null}
          onClose={closeModals}
          onSaved={onSaved}
        />
      )}
      {connectTarget && (
        <ConnectModal
          account={connectTarget}
          onClose={() => setConnectTarget(null)}
          onDone={() => { setConnectTarget(null) }}
        />
      )}
    </div>
  )
}
