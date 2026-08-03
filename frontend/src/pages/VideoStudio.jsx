import { useState, useRef, useEffect } from 'react'
import { useAccount } from '../contexts/AccountContext'

// ── Constants ──────────────────────────────────────────────────────────────────

const LANGUAGES = [
  { value: 'tl', label: 'Taglish (Filipino)' },
  { value: 'en', label: 'English' },
  { value: 'es', label: 'Spanish' },
  { value: 'id', label: 'Indonesian' },
]

const TTS_VOICES = {
  tl: [
    { value: 'fil-PH-BlessicaNeural', label: 'Blessica (Filipino, female)' },
    { value: 'fil-PH-AngeloNeural',   label: 'Angelo (Filipino, male)' },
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

// Icons for account content pillars
const CUSTOM_ICONS = ['◆','▲','●','■','★','◉','◈','▶','◎','⬡']

function pillarMeta(p, idx = 0) {
  return { id: p, label: p, icon: CUSTOM_ICONS[idx % CUSTOM_ICONS.length] }
}

// Mirror of backend _calc_scenes for UI estimates
function calcScenes(targetSecs) {
  const s = Math.max(15, targetSecs)
  const sceneDur = Math.max(10, Math.min(90, 10 + Math.floor(s / 120) * 5))
  return Math.max(3, Math.min(60, Math.round(s / sceneDur)))
}

function fmtDuration(totalSecs) {
  const h = Math.floor(totalSecs / 3600)
  const m = Math.floor((totalSecs % 3600) / 60)
  const s = totalSecs % 60
  if (h > 0) return `${h}h ${m}m`
  if (m > 0) return s > 0 ? `${m}m ${s}s` : `${m}m`
  return `${s}s`
}

// Estimate generation time: ~30s per scene
function estGenMinutes(sceneCount) {
  return Math.ceil(sceneCount * 0.5)
}

// ── Small components ───────────────────────────────────────────────────────────

function StepDot({ n, label, active, done }) {
  return (
    <div className="flex flex-col items-center gap-1">
      <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold transition-all
        ${done   ? 'bg-emerald-600 text-white'
        : active ? 'bg-emerald-500 text-white ring-2 ring-emerald-400/50'
                 : 'bg-gray-700 text-gray-500'}`}>
        {done ? '✓' : n}
      </div>
      <span className={`text-[10px] uppercase tracking-wide ${active ? 'text-emerald-400' : 'text-gray-600'}`}>{label}</span>
    </div>
  )
}

function StepBar({ step }) {
  const steps = ['Topic', 'Script', 'Generate', 'Result']
  const idx = { topic: 0, script: 1, generating: 2, result: 3 }[step] ?? 0
  return (
    <div className="flex items-center gap-0 mb-6">
      {steps.map((label, i) => (
        <div key={label} className="flex items-center">
          <StepDot n={i + 1} label={label} active={idx === i} done={idx > i} />
          {i < steps.length - 1 && (
            <div className={`w-12 h-0.5 mt-[-10px] mx-1 ${idx > i ? 'bg-emerald-700' : 'bg-gray-700'}`} />
          )}
        </div>
      ))}
    </div>
  )
}

function TopicCard({ topic, selected, onClick }) {
  return (
    <button onClick={onClick}
      className={`w-full text-left rounded-lg px-4 py-3 border text-sm transition-all
        ${selected
          ? 'bg-emerald-900/40 border-emerald-500 text-emerald-300 font-medium'
          : 'bg-gray-700/50 border-gray-700 text-gray-300 hover:border-gray-500 hover:text-white'}`}>
      {topic}
    </button>
  )
}

function Spinner({ size = 4 }) {
  return (
    <svg className={`animate-spin w-${size} h-${size} text-emerald-400`} fill="none" viewBox="0 0 24 24">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor"
        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
    </svg>
  )
}

function DurationPicker({ hours, minutes, seconds, onChange }) {
  const totalSecs = hours * 3600 + minutes * 60 + seconds || 60
  const scenes = calcScenes(totalSecs)
  const genMins = estGenMinutes(scenes)
  const isLong = totalSecs > 300   // > 5 minutes

  function set(field, raw) {
    const v = Math.max(0, parseInt(raw, 10) || 0)
    const next = { hours, minutes, seconds, [field]: v }
    // Clamp minutes/seconds to 59
    if (field === 'minutes' || field === 'seconds') next[field] = Math.min(59, v)
    if (field === 'hours') next[field] = Math.min(23, v)
    onChange(next)
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        {[['hours', hours, 'h', 23], ['minutes', minutes, 'm', 59], ['seconds', seconds, 's', 59]].map(
          ([field, val, label, max]) => (
            <div key={field} className="flex items-center gap-1">
              <input
                type="number" min={0} max={max} value={val}
                onChange={e => set(field, e.target.value)}
                className="w-14 bg-gray-700 border border-gray-600 text-white text-center
                           text-sm rounded-lg py-1.5 outline-none focus:ring-2
                           focus:ring-emerald-500 [appearance:textfield]
                           [&::-webkit-inner-spin-button]:appearance-none"
              />
              <span className="text-xs text-gray-500 font-medium">{label}</span>
            </div>
          )
        )}
        <span className="text-xs text-gray-600 ml-1">
          = {fmtDuration(totalSecs)} · ~{scenes} scenes · ~{genMins}m to generate
        </span>
      </div>
      {isLong && (
        <p className="text-xs text-amber-500/80">
          Long videos take significant time to generate — ensure your backend stays running.
        </p>
      )}
    </div>
  )
}

function ProgressLine({ event }) {
  const done = event.stage === 'scene'
    ? event.msg?.includes('✓')
    : ['encode', 'concat', 'subtitles', 'done'].includes(event.stage)

  const isErr = event.stage === 'error'
  return (
    <div className={`flex items-start gap-2 text-xs ${isErr ? 'text-red-400' : done ? 'text-gray-400' : 'text-emerald-300'}`}>
      <span className="mt-0.5 flex-shrink-0 w-4">
        {isErr ? '✗' : done ? '✓' : <Spinner size={3} />}
      </span>
      <span>{event.msg}</span>
    </div>
  )
}

// ── Advanced tools (old UI, collapsible) ──────────────────────────────────────

function ClipSearch() {
  const [query, setQuery] = useState('')
  const [clips, setClips] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const search = async () => {
    if (!query.trim()) return
    setLoading(true); setError(''); setClips(null)
    try {
      const res  = await fetch(`/api/video/search-clips?query=${encodeURIComponent(query)}&limit=3`)
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Search failed')
      setClips(data.clips)
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <input value={query} onChange={e => setQuery(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && search()}
          placeholder="tropical beach, earthquake, family reunion…"
          className="flex-1 bg-gray-700 text-white text-sm rounded-lg px-3 py-2
                     outline-none focus:ring-2 focus:ring-emerald-500 placeholder-gray-600" />
        <button onClick={search} disabled={loading || !query.trim()}
          className="bg-emerald-700 hover:bg-emerald-600 disabled:bg-gray-700
                     disabled:cursor-not-allowed text-white text-sm px-4 rounded-lg transition-colors">
          {loading ? '…' : 'Search'}
        </button>
      </div>
      {error && <p className="text-red-400 text-xs">{error}</p>}
      {clips && clips.length > 0 && (
        <div className="grid grid-cols-3 gap-2">
          {clips.map(c => (
            <div key={c.id} className="bg-gray-900/60 rounded-lg overflow-hidden">
              <video src={c.url} className="w-full aspect-video object-cover" muted loop autoPlay />
              <p className="text-[10px] text-gray-600 px-2 py-1">{c.width}×{c.height}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Main wizard ────────────────────────────────────────────────────────────────

export default function VideoStudio() {
  const { active } = useAccount()

  const [step, setStep] = useState('topic')

  // Quick-pick chips come only from the account's configured pillars
  const accountPillars = (active?.pillars || []).map((p, i) => pillarMeta(p, i))

  // Step 1: topic + language/voice + duration — initialized from active account
  const [pillar,       setPillar]       = useState(() => accountPillars[0]?.label || '')
  const [language,     setLanguage]     = useState(() => active?.language || 'en')
  const [ttsVoice,     setTtsVoice]     = useState(() => active?.tts_voice || 'en-US-JennyNeural')
  const [durationH,    setDurationH]    = useState(0)
  const [durationM,    setDurationM]    = useState(1)
  const [durationS,    setDurationS]    = useState(0)
  const [customTopic,  setCustomTopic]  = useState('')
  const [topics,       setTopics]       = useState(null)
  const [topicsLoading,setTopicsLoading]= useState(false)
  const [selectedTopic,setSelectedTopic]= useState(null)

  // Sync language, voice, and pillar when active account changes (only when not mid-generation)
  useEffect(() => {
    if (active && step === 'topic') {
      setLanguage(active.language || 'en')
      setTtsVoice(active.tts_voice || 'en-US-JennyNeural')
      // Reset to first pillar label of the new account
      const firstPillar = active.pillars?.[0]
      if (firstPillar) setPillar(pillarMeta(firstPillar, 0).label || firstPillar)
    }
  }, [active?.id])

  const totalSecs = Math.max(15, durationH * 3600 + durationM * 60 + durationS)

  function changeLang(lang) {
    setLanguage(lang)
    setTtsVoice(DEFAULT_VOICE[lang] || (TTS_VOICES[lang]?.[0]?.value ?? ''))
  }

  function changeDuration({ hours, minutes, seconds }) {
    setDurationH(hours); setDurationM(minutes); setDurationS(seconds)
  }

  // Step 2: script
  const [scriptLoading, setScriptLoading] = useState(false)
  const [scriptError,   setScriptError]   = useState('')
  const [scenes,        setScenes]        = useState([])     // [{idx,text,keywords}]
  const [caption,       setCaption]       = useState('')
  const [hashtags,      setHashtags]      = useState([])
  const [charUsed,      setCharUsed]      = useState('')

  // Step 3: generating
  const [progressLines, setProgressLines] = useState([])
  const [pct,           setPct]           = useState(0)
  const [genError,      setGenError]      = useState('')
  const esRef = useRef(null)

  // Step 4: result
  const [filename,    setFilename]    = useState('')
  const [finalCaption,setFinalCaption]= useState('')
  const [finalTags,   setFinalTags]   = useState([])
  const [posting,     setPosting]     = useState(false)
  const [postResult,  setPostResult]  = useState(null)

  // Advanced toggle
  const [showAdvanced, setShowAdvanced] = useState(false)

  // Clip cache
  const [cacheClearing, setCacheClearing] = useState(false)
  const [cacheMsg,      setCacheMsg]      = useState('')

  const clearClipCache = async () => {
    setCacheClearing(true); setCacheMsg('')
    try {
      const res  = await fetch('/api/video/studio/clip-cache', { method: 'DELETE' })
      const data = await res.json()
      setCacheMsg(res.ok ? `Cleared ${data.cleared} cached clip(s)` : (data.detail || 'Failed'))
      setTimeout(() => setCacheMsg(''), 4000)
    } catch (e) { setCacheMsg('Error: ' + e.message) }
    setCacheClearing(false)
  }

  // ── Step 1: suggest topics ────────────────────────────────────────────────

  const loadTopics = async () => {
    setTopicsLoading(true); setTopics(null); setSelectedTopic(null)
    try {
      const res  = await fetch('/api/video/studio/topics', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pillar, count: 5, account_id: active?.id }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed')
      setTopics(data.topics)
    } catch (e) { setTopics([]) }
    finally { setTopicsLoading(false) }
  }

  const pickTopic = (topic) => {
    setSelectedTopic(topic)
  }

  const goToScript = async () => {
    const topic = selectedTopic || customTopic.trim() || `Trending topics in ${pillar || 'this category'}`
    setSelectedTopic(topic)
    setScriptLoading(true)
    setScriptError('')
    setStep('script')
    try {
      const res  = await fetch('/api/video/studio/script', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pillar, topic, language, tts_voice: ttsVoice, account_id: active?.id, target_duration_secs: totalSecs }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Script generation failed')
      const loaded = data.scenes || []
      const hasContent = loaded.some(s => s.text?.trim())
      if (!hasContent && loaded.length > 0) {
        setScriptError('Script loaded but scene text is empty — the LLM may have timed out or returned a bad response. Try regenerating.')
      }
      setScenes(loaded)
      setCaption(data.caption || '')
      setHashtags(data.hashtags || [])
      setCharUsed(data.character_used || '')
    } catch (e) {
      setScriptError(`Script generation failed: ${e.message}`)
      setScenes([])
    }
    setScriptLoading(false)
  }

  // ── Step 3: generate video (SSE) ─────────────────────────────────────────

  const startGeneration = async () => {
    setProgressLines([]); setPct(0); setGenError(''); setStep('generating')

    // Register job
    let jobId
    try {
      const res  = await fetch('/api/video/studio/start', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pillar, topic: selectedTopic, scenes, caption, hashtags, language, tts_voice: ttsVoice, account_id: active?.id, target_duration_secs: totalSecs }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to start')
      jobId = data.job_id
    } catch (e) {
      setGenError(e.message); return
    }

    // SSE stream
    if (esRef.current) esRef.current.close()
    const es = new EventSource(`/api/video/studio/stream/${jobId}`)
    esRef.current = es

    es.onmessage = (e) => {
      try {
        const event = JSON.parse(e.data)
        setProgressLines(prev => [...prev, event])
        if (event.pct !== undefined) setPct(event.pct)

        if (event.stage === 'done') {
          es.close()
          setFilename(event.filename)
          setFinalCaption(event.caption || caption)
          setFinalTags(event.hashtags || hashtags)
          if (event.scenes?.length) setScenes(event.scenes)
          setTimeout(() => setStep('result'), 600)
        }
        if (event.stage === 'error') {
          es.close()
          setGenError(event.msg)
        }
      } catch {}
    }
    es.onerror = () => {
      es.close()
      setGenError('Connection lost. Check if the backend is running.')
    }
  }

  useEffect(() => () => esRef.current?.close(), [])

  // ── Step 4: post as reel ──────────────────────────────────────────────────

  const postAsReel = async () => {
    setPosting(true); setPostResult(null)
    try {
      // Upload to catbox first via backend
      const uploadRes = await fetch('/api/social/post-reel', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_url: `/media/videos/${filename}`,
          caption: `${finalCaption}\n\n${finalTags.map(t => `#${t}`).join(' ')}`,
        }),
      })
      const data = await uploadRes.json()
      setPostResult({ ok: uploadRes.ok, data })
    } catch (e) {
      setPostResult({ ok: false, data: { detail: e.message } })
    }
    setPosting(false)
  }

  // ── Helpers ───────────────────────────────────────────────────────────────

  const resetAll = () => {
    setStep('topic'); setTopics(null); setSelectedTopic(null); setCustomTopic('')
    setLanguage(active?.language || 'en'); setTtsVoice(active?.tts_voice || 'en-US-JennyNeural')
    setDurationH(0); setDurationM(1); setDurationS(0)
    const fp = active?.pillars?.[0]
    if (fp) setPillar(pillarMeta(fp, 0).label || fp)
    setScenes([]); setCaption(''); setHashtags([]); setCharUsed(''); setScriptError('')
    setProgressLines([]); setPct(0); setGenError('')
    setFilename(''); setFinalCaption(''); setFinalTags([]); setPostResult(null)
  }

  const updateSceneText = (idx, text) =>
    setScenes(prev => prev.map(s => s.idx === idx ? { ...s, text } : s))

  const removeHashtag = (tag) => setHashtags(prev => prev.filter(t => t !== tag))
  const addHashtag = (e) => {
    if (e.key === 'Enter' && e.target.value.trim()) {
      const t = e.target.value.trim().replace(/^#/, '')
      if (!hashtags.includes(t)) setHashtags(prev => [...prev, t])
      e.target.value = ''
    }
  }

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="max-w-3xl mx-auto space-y-6">

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Video Studio</h1>
          <p className="text-sm text-gray-400 mt-0.5">
            AI-powered short-form video — topic → script → generate → post
            {active && <span className="ml-2 text-emerald-400 font-medium">· {active.name}</span>}
          </p>
        </div>
        {step !== 'topic' && (
          <button onClick={resetAll}
            className="text-xs text-gray-500 hover:text-gray-300 border border-gray-700
                       hover:border-gray-600 rounded-lg px-3 py-1.5 transition-colors">
            ← Start over
          </button>
        )}
      </div>

      {/* Step bar */}
      <StepBar step={step} />

      {/* ── STEP 1: TOPIC ─────────────────────────────────────────────────── */}
      {step === 'topic' && (
        <div className="space-y-5">

          {/* Content category — freeform, with account pillar chips as quick-picks */}
          <div className="bg-gray-800 rounded-xl p-5 space-y-3">
            <div>
              <p className="text-sm font-medium text-gray-300">Content Category</p>
              <p className="text-xs text-gray-500 mt-0.5">
                Type any niche or topic category — not limited to presets.
              </p>
            </div>
            <input
              value={pillar}
              onChange={e => { setPillar(e.target.value); setTopics(null); setSelectedTopic(null) }}
              placeholder="e.g. Travel vlogs, Tech tips, Local news, Cooking, Fitness…"
              className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2.5
                         outline-none focus:ring-2 focus:ring-emerald-500 placeholder-gray-600"
            />
            {accountPillars.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-0.5">
                <span className="text-xs text-gray-600 self-center mr-0.5">Quick pick:</span>
                {accountPillars.map(p => (
                  <button key={p.id}
                    onClick={() => { setPillar(p.label || p.id); setTopics(null); setSelectedTopic(null) }}
                    className={`inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-full border transition-all
                      ${pillar === (p.label || p.id) || pillar === p.id
                        ? 'bg-emerald-900/40 border-emerald-500 text-emerald-300'
                        : 'bg-gray-700/60 border-gray-700 text-gray-400 hover:border-gray-500 hover:text-white'}`}>
                    {p.icon} {p.label || p.id}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Language + Voice */}
          <div className="bg-gray-800 rounded-xl p-5 space-y-4">
            <p className="text-sm font-medium text-gray-300">Language & Voice</p>
            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <span className="text-xs text-gray-500 mb-1.5 block">Script Language</span>
                <select value={language} onChange={e => changeLang(e.target.value)}
                  className="w-full bg-gray-700 border border-gray-600 text-white text-sm rounded-lg
                             px-3 py-2 focus:outline-none focus:ring-2 focus:ring-emerald-500">
                  {LANGUAGES.map(l => <option key={l.value} value={l.value}>{l.label}</option>)}
                </select>
              </label>
              <label className="block">
                <span className="text-xs text-gray-500 mb-1.5 block">TTS Voice</span>
                <select value={ttsVoice} onChange={e => setTtsVoice(e.target.value)}
                  className="w-full bg-gray-700 border border-gray-600 text-white text-sm rounded-lg
                             px-3 py-2 focus:outline-none focus:ring-2 focus:ring-emerald-500">
                  {(TTS_VOICES[language] || TTS_VOICES.en).map(v =>
                    <option key={v.value} value={v.value}>{v.label}</option>)}
                </select>
              </label>
            </div>

            {/* Duration */}
            <div>
              <p className="text-xs text-gray-500 mb-2">Target Video Duration</p>
              <DurationPicker
                hours={durationH} minutes={durationM} seconds={durationS}
                onChange={changeDuration}
              />
            </div>
          </div>

          {/* Topic input */}
          <div className="bg-gray-800 rounded-xl p-5 space-y-4">
            <div>
              <p className="text-sm font-medium text-gray-300 mb-1">Topic</p>
              <p className="text-xs text-gray-500">
                Type your own topic, or click "Generate Ideas" to get AI suggestions.
              </p>
            </div>

            <input value={customTopic} onChange={e => setCustomTopic(e.target.value)}
              placeholder="e.g. How to start investing in 2025, Top travel destinations, Best budget recipes…"
              className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2.5
                         outline-none focus:ring-2 focus:ring-emerald-500 placeholder-gray-600" />

            <button onClick={loadTopics} disabled={topicsLoading || !pillar.trim()}
              className="text-sm bg-gray-700 hover:bg-gray-600 disabled:opacity-50
                         text-gray-300 px-4 py-2 rounded-lg transition-colors flex items-center gap-2">
              {topicsLoading ? <><Spinner size={4} />Generating ideas…</> : '✦ Generate Topic Ideas'}
            </button>

            {topics && (
              <div className="space-y-2">
                <p className="text-xs text-gray-500">Click a topic to select:</p>
                {topics.map((t, i) => (
                  <TopicCard key={i} topic={t}
                    selected={selectedTopic === t}
                    onClick={() => { setSelectedTopic(t); setCustomTopic('') }} />
                ))}
              </div>
            )}
          </div>

          {/* Clip cache control */}
          <div className="flex items-center gap-3">
            <button
              onClick={goToScript}
              disabled={!pillar.trim() || (!selectedTopic && !customTopic.trim())}
              className="flex-1 bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700
                         disabled:cursor-not-allowed text-white font-semibold py-3
                         rounded-xl transition-colors text-sm">
              {!pillar.trim() ? 'Enter a content category first' : 'Generate Script →'}
            </button>
            <button
              onClick={clearClipCache}
              disabled={cacheClearing}
              title="Clear cached Pexels clips so next video fetches fresh ones"
              className="flex-shrink-0 bg-gray-700 hover:bg-gray-600 disabled:opacity-50
                         text-gray-300 hover:text-white text-xs px-3 py-3 rounded-xl
                         border border-gray-600 hover:border-gray-500 transition-colors whitespace-nowrap">
              {cacheClearing ? '…' : '🗑 Fresh Clips'}
            </button>
          </div>
          {cacheMsg && (
            <p className={`text-xs text-center ${cacheMsg.startsWith('Error') ? 'text-red-400' : 'text-emerald-400'}`}>
              {cacheMsg}
            </p>
          )}
        </div>
      )}

      {/* ── STEP 2: SCRIPT ────────────────────────────────────────────────── */}
      {step === 'script' && (
        <div className="space-y-5">

          {scriptLoading ? (
            <div className="bg-gray-800 rounded-xl p-10 flex flex-col items-center gap-3">
              <Spinner size={8} />
              <p className="text-sm text-gray-400">Generating your script…</p>
            </div>
          ) : (
            <>
              {/* Script error / empty-text warning */}
              {scriptError && (
                <div className="bg-red-900/20 border border-red-700/40 rounded-xl px-4 py-3 space-y-2">
                  <p className="text-sm text-red-400">{scriptError}</p>
                  <button onClick={goToScript}
                    className="text-xs text-emerald-400 hover:text-emerald-300 underline">
                    Try again
                  </button>
                </div>
              )}

              {/* Script info */}
              <div className="bg-gray-800 rounded-xl p-4 flex items-center gap-3">
                <div className="w-8 h-8 bg-emerald-900/50 rounded-full flex items-center justify-center text-sm">
                  {accountPillars.find(p => p.id === pillar || p.label === pillar)?.icon || '🎬'}
                </div>
                <div>
                  <p className="text-sm text-white font-medium">{selectedTopic}</p>
                  <p className="text-xs text-gray-500">
                    {charUsed ? `${charUsed} · ` : ''}{pillar}
                  </p>
                </div>
                <button onClick={() => setStep('topic')}
                  className="ml-auto text-xs text-gray-600 hover:text-gray-400">
                  Change
                </button>
              </div>

              {/* Scenes */}
              <div className="bg-gray-800 rounded-xl p-5 space-y-3">
                <p className="text-sm font-medium text-gray-300">
                  {scenes.length} Scene{scenes.length !== 1 ? 's' : ''} — edit if needed
                  <span className="ml-2 text-xs text-gray-600 font-normal">({fmtDuration(totalSecs)} target)</span>
                </p>
                <div className="space-y-2">
                  {scenes.map((sc, i) => (
                    <div key={sc.idx} className="flex gap-2 items-start">
                      <span className="flex-shrink-0 w-5 h-5 bg-emerald-900/60 text-emerald-400
                                       rounded-full flex items-center justify-center text-[10px] font-bold mt-1.5">
                        {i + 1}
                      </span>
                      <textarea
                        value={sc.text}
                        onChange={e => updateSceneText(sc.idx, e.target.value)}
                        rows={2}
                        className="flex-1 bg-gray-700 text-white text-sm rounded-lg px-3 py-2
                                   outline-none focus:ring-2 focus:ring-emerald-500 resize-none" />
                    </div>
                  ))}
                </div>
              </div>

              {/* Caption */}
              <div className="bg-gray-800 rounded-xl p-5 space-y-2">
                <p className="text-sm font-medium text-gray-300">Instagram Caption</p>
                <textarea value={caption} onChange={e => setCaption(e.target.value)} rows={5}
                  className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2.5
                             outline-none focus:ring-2 focus:ring-emerald-500 resize-none" />
              </div>

              {/* Hashtags */}
              <div className="bg-gray-800 rounded-xl p-5 space-y-3">
                <p className="text-sm font-medium text-gray-300">Hashtags
                  <span className="ml-2 text-xs text-gray-600 font-normal">{hashtags.length} tags</span>
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {hashtags.map(tag => (
                    <span key={tag}
                      className="inline-flex items-center gap-1 bg-gray-700 text-emerald-400
                                 text-xs rounded-full px-2.5 py-0.5">
                      #{tag}
                      <button onClick={() => removeHashtag(tag)}
                        className="text-gray-500 hover:text-red-400 transition-colors">×</button>
                    </span>
                  ))}
                </div>
                <input onKeyDown={addHashtag} placeholder="Type a tag + Enter to add"
                  className="w-full bg-gray-700 text-white text-xs rounded-lg px-3 py-2
                             outline-none focus:ring-2 focus:ring-emerald-500 placeholder-gray-600" />
              </div>

              <button onClick={startGeneration}
                disabled={scenes.every(s => !s.text?.trim())}
                className="w-full bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700
                           disabled:cursor-not-allowed text-white font-bold py-3
                           rounded-xl transition-colors text-sm">
                Generate Video →
              </button>
            </>
          )}
        </div>
      )}

      {/* ── STEP 3: GENERATING ────────────────────────────────────────────── */}
      {step === 'generating' && (
        <div className="space-y-5">
          <div className="bg-gray-800 rounded-xl p-5 space-y-4">

            {/* Progress bar */}
            <div className="space-y-1.5">
              <div className="flex justify-between text-xs text-gray-500">
                <span>Generating video…</span>
                <span>{pct}%</span>
              </div>
              <div className="h-2 bg-gray-700 rounded-full overflow-hidden">
                <div
                  className="h-full bg-emerald-500 transition-all duration-500 rounded-full"
                  style={{ width: `${pct}%` }} />
              </div>
            </div>

            {/* Progress log */}
            <div className="space-y-1.5 max-h-72 overflow-y-auto pr-1">
              {progressLines.map((e, i) => (
                <ProgressLine key={i} event={e} />
              ))}
              {progressLines.length === 0 && (
                <div className="flex items-center gap-2 text-xs text-emerald-300">
                  <Spinner size={3} /><span>Connecting…</span>
                </div>
              )}
            </div>

            {genError && (
              <div className="bg-red-900/20 border border-red-700/40 rounded-lg px-3 py-2">
                <p className="text-xs text-red-400">{genError}</p>
                <button onClick={() => setStep('script')}
                  className="text-xs text-gray-500 hover:text-gray-300 mt-1.5 underline">
                  ← Back to script
                </button>
              </div>
            )}

            <p className="text-[10px] text-gray-600 text-center">
              ~{estGenMinutes(calcScenes(totalSecs))} min estimated · AI images + TTS + FFmpeg per scene
            </p>
          </div>

          {/* Script preview while generating */}
          {scenes.length > 0 && (
            <div className="bg-gray-800/60 rounded-xl p-4 space-y-2">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">
                Script being rendered — {scenes.length} scenes
              </p>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {scenes.map((sc, i) => (
                  <div key={sc.idx ?? i} className="flex gap-2 text-xs">
                    <span className="flex-shrink-0 w-4 h-4 bg-gray-700 text-gray-500 rounded-full
                                     flex items-center justify-center text-[9px] font-bold mt-0.5">
                      {i + 1}
                    </span>
                    <p className="text-gray-500 leading-relaxed line-clamp-2">{sc.text}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── STEP 4: RESULT ────────────────────────────────────────────────── */}
      {step === 'result' && (
        <div className="space-y-5">

          {/* Video player */}
          <div className="bg-gray-800 rounded-xl p-5 flex flex-col items-center gap-4">
            <div className="w-[270px]">
              <video
                key={filename}
                controls
                className="w-full rounded-xl shadow-2xl"
                style={{ aspectRatio: '9/16' }}>
                <source src={`/api/video/download/${filename}`} type="video/mp4" />
              </video>
            </div>

            <div className="flex gap-3 w-full max-w-sm">
              <a href={`/api/video/download/${filename}`} download
                className="flex-1 text-center bg-emerald-700 hover:bg-emerald-600 text-white
                           font-semibold py-2.5 rounded-xl text-sm transition-colors">
                Download MP4
              </a>
              <button onClick={resetAll}
                className="flex-1 text-center bg-gray-700 hover:bg-gray-600 text-gray-300
                           font-medium py-2.5 rounded-xl text-sm transition-colors">
                New Video
              </button>
            </div>
          </div>

          {/* Script used */}
          {scenes.length > 0 && (
            <div className="bg-gray-800 rounded-xl p-5 space-y-3">
              <p className="text-sm font-medium text-gray-300">
                Script
                <span className="ml-2 text-xs text-gray-600 font-normal">{scenes.length} scenes</span>
              </p>
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {scenes.map((sc, i) => (
                  <div key={sc.idx ?? i} className="flex gap-2 text-xs">
                    <span className="flex-shrink-0 w-5 h-5 bg-emerald-900/60 text-emerald-500
                                     rounded-full flex items-center justify-center text-[10px] font-bold mt-0.5">
                      {i + 1}
                    </span>
                    <p className="text-gray-400 leading-relaxed">{sc.text}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Caption editor */}
          <div className="bg-gray-800 rounded-xl p-5 space-y-2">
            <p className="text-sm font-medium text-gray-300">Caption</p>
            <textarea value={finalCaption} onChange={e => setFinalCaption(e.target.value)} rows={6}
              className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2.5
                         outline-none focus:ring-2 focus:ring-emerald-500 resize-none" />
          </div>

          {/* Hashtags */}
          {finalTags.length > 0 && (
            <div className="bg-gray-800 rounded-xl p-4">
              <div className="flex flex-wrap gap-1.5">
                {finalTags.map(tag => (
                  <span key={tag}
                    className="inline-block bg-gray-700 text-emerald-400 text-xs rounded-full px-2.5 py-0.5">
                    #{tag}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Post to Instagram */}
          <div className="bg-gray-800 rounded-xl p-5 space-y-3">
            <p className="text-sm font-medium text-gray-300">Post as Instagram Reel</p>

            {postResult ? (
              <div className={`rounded-lg px-3 py-2 text-xs
                ${postResult.ok
                  ? 'bg-emerald-900/20 border border-emerald-800/40 text-emerald-400'
                  : 'bg-red-900/20 border border-red-700/40 text-red-400'}`}>
                {postResult.ok
                  ? `✓ Posted! ID: ${postResult.data?.post_id || postResult.data?.id || 'done'}`
                  : `✗ ${postResult.data?.detail || postResult.data?.error || 'Failed'}`}
              </div>
            ) : (
              <button onClick={postAsReel} disabled={posting}
                className="w-full bg-gradient-to-r from-purple-600 to-pink-600
                           hover:from-purple-500 hover:to-pink-500 disabled:opacity-50
                           disabled:cursor-not-allowed text-white font-semibold py-2.5
                           rounded-xl transition-all text-sm flex items-center justify-center gap-2">
                {posting ? <><Spinner size={4} />Uploading & posting…</> : '📱 Post to Instagram'}
              </button>
            )}

            <p className="text-[10px] text-gray-600 text-center">
              Uploads to catbox.moe first · requires Instagram connected in Social Manager
            </p>
          </div>
        </div>
      )}

      {/* ── ADVANCED TOOLS (collapsed) ────────────────────────────────────── */}
      <div className="border-t border-gray-800 pt-4">
        <button onClick={() => setShowAdvanced(v => !v)}
          className="text-xs text-gray-600 hover:text-gray-400 transition-colors flex items-center gap-1.5">
          <span>{showAdvanced ? '▾' : '▸'}</span>
          Advanced Tools (Clip Search / Recent Videos)
        </button>

        {showAdvanced && (
          <div className="mt-4 space-y-4">
            {/* Clip cache manager */}
            <div className="bg-gray-800 rounded-xl p-4 space-y-3">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Clip Cache</p>
              <p className="text-xs text-gray-500">
                The app caches Pexels clips to speed up generation. Clear the cache to force
                fresh downloads — useful when clips feel repetitive or unrelated to your topic.
              </p>
              <div className="flex items-center gap-3">
                <button
                  onClick={clearClipCache}
                  disabled={cacheClearing}
                  className="bg-red-900/40 hover:bg-red-900/70 border border-red-700/40
                             hover:border-red-600 disabled:opacity-50 text-red-300
                             hover:text-red-200 text-xs px-4 py-2 rounded-lg transition-colors">
                  {cacheClearing ? 'Clearing…' : 'Clear All Cached Clips'}
                </button>
                {cacheMsg && (
                  <span className={`text-xs ${cacheMsg.startsWith('Error') ? 'text-red-400' : 'text-emerald-400'}`}>
                    {cacheMsg}
                  </span>
                )}
              </div>
            </div>

            <div className="bg-gray-800 rounded-xl p-4 space-y-3">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Pexels Clip Search</p>
              <ClipSearch />
            </div>

            <RecentVideos />
          </div>
        )}
      </div>
    </div>
  )
}


// ── Recent videos (kept from old UI) ─────────────────────────────────────────

function RecentVideos() {
  const [videos,  setVideos]  = useState(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const res  = await fetch('/api/video/list')
      const data = await res.json()
      setVideos(data.videos || [])
    } catch { setVideos([]) }
    finally { setLoading(false) }
  }

  const fmt = (b) => b < 1048576 ? `${(b/1024).toFixed(1)} KB` : `${(b/1048576).toFixed(1)} MB`

  return (
    <div className="bg-gray-800 rounded-xl p-4 space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Recent Videos</p>
        <button onClick={load} disabled={loading}
          className="text-xs text-emerald-400 hover:text-emerald-300 disabled:opacity-40">
          {loading ? 'Loading…' : 'Load'}
        </button>
      </div>
      {videos === null && <p className="text-xs text-gray-600">Click Load to list generated videos.</p>}
      {videos && videos.length === 0 && <p className="text-xs text-gray-600">No videos yet.</p>}
      {videos && videos.map(v => (
        <div key={v.filename} className="flex items-center justify-between text-xs border-b border-gray-700 pb-2">
          <div>
            <p className="text-white font-mono">{v.filename}</p>
            <p className="text-gray-600">{fmt(v.size_bytes)}</p>
          </div>
          <a href={`/api/video/download/${v.filename}`} download
            className="text-emerald-400 hover:text-emerald-300">
            Download
          </a>
        </div>
      ))}
    </div>
  )
}
