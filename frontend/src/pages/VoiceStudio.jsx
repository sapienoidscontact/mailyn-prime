import { useState, useRef, useEffect } from 'react'
import { useAccount } from '../contexts/AccountContext'

// ── Language / voice options (mirrored from AccountsPage) ─────────────────────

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

const SAMPLE_SCRIPTS = {
  tl: [
    "Alam ba ninyo ang pinakamadaling paraan para mamuhunan ng maliit na halaga ngayong taon?",
    "Tatlong simpleng bagay ang magbabago ng inyong buhay kung gagawin ninyo araw-araw.",
    "Ito ang pinaka-importanteng dapat malaman ng bawat isa tungkol sa digital na mundo.",
  ],
  en: [
    "Here are three things you should know before starting any new habit this year.",
    "The fastest way to learn a new skill — and why most people get it wrong.",
    "What successful people do in the first hour of their morning that changes everything.",
  ],
  es: [
    "Tres hábitos simples que pueden transformar tu vida en solo 30 días.",
    "Lo que la gente exitosa hace diferente cada mañana — y por qué funciona.",
  ],
  id: [
    "Tiga kebiasaan sederhana yang bisa mengubah hidupmu dalam 30 hari.",
    "Cara tercepat belajar keterampilan baru yang sering diabaikan orang.",
  ],
}

export default function VoiceStudio() {
  const { active } = useAccount()

  const [language, setLanguage] = useState(() => active?.language || 'en')
  const [voice,    setVoice]    = useState(() => active?.tts_voice || 'en-US-JennyNeural')

  // Sync language + voice when active account changes
  useEffect(() => {
    if (active) {
      setLanguage(active.language || 'en')
      setVoice(active.tts_voice || 'en-US-JennyNeural')
    }
  }, [active?.id])
  const [text, setText]         = useState('')
  const [loading, setLoading]   = useState(false)
  const [error, setError]       = useState('')
  const [audioUrl, setAudioUrl] = useState(null)
  const [history, setHistory]   = useState([])
  const audioRef = useRef(null)

  const voices = TTS_VOICES[language] || TTS_VOICES.en
  const samples = SAMPLE_SCRIPTS[language] || SAMPLE_SCRIPTS.en

  function changeLanguage(lang) {
    setLanguage(lang)
    setVoice(DEFAULT_VOICE[lang] || (TTS_VOICES[lang]?.[0]?.value ?? ''))
  }

  const generate = async () => {
    if (!text.trim()) return
    setLoading(true); setError(''); setAudioUrl(null)
    try {
      const res = await fetch('/api/voice/tts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, voice }),
      })
      if (!res.ok) {
        let msg = 'TTS failed'
        try { const err = await res.json(); msg = err.detail || msg } catch {}
        throw new Error(msg)
      }
      const blob = await res.blob()
      const url  = URL.createObjectURL(blob)
      setAudioUrl(url)
      setHistory(h => [{ text: text.slice(0, 60), url, voice, id: Date.now() }, ...h.slice(0, 9)])
      setTimeout(() => audioRef.current?.play(), 100)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const testClassify = async () => {
    if (!text.trim()) return
    setLoading(true); setError('')
    try {
      const res = await fetch('/api/voice/classify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ transcript: text }),
      })
      const data = await res.json()
      alert(JSON.stringify(data, null, 2))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Voice Studio</h1>
        <p className="text-sm text-gray-400 mt-1">
          Preview TTS output in any language. Test voice commands using the intent classifier.
          {active && <span className="ml-2 text-emerald-400 font-medium">· {active.name}</span>}
        </p>
      </div>

      {/* Language + Voice selector */}
      <div className="bg-gray-800 rounded-xl p-5 space-y-4">
        <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide">Voice Settings</p>
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="text-xs text-gray-500 mb-1.5 block">Language</span>
            <select value={language} onChange={e => changeLanguage(e.target.value)}
              className="w-full bg-gray-700 border border-gray-600 text-white text-sm rounded-lg
                         px-3 py-2 focus:outline-none focus:ring-2 focus:ring-emerald-500">
              {LANGUAGES.map(l => <option key={l.value} value={l.value}>{l.label}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="text-xs text-gray-500 mb-1.5 block">TTS Voice</span>
            <select value={voice} onChange={e => setVoice(e.target.value)}
              className="w-full bg-gray-700 border border-gray-600 text-white text-sm rounded-lg
                         px-3 py-2 focus:outline-none focus:ring-2 focus:ring-emerald-500">
              {voices.map(v => <option key={v.value} value={v.value}>{v.label}</option>)}
            </select>
          </label>
        </div>
      </div>

      {/* TTS input */}
      <div className="bg-gray-800 rounded-xl p-5 space-y-4">
        <div>
          <label className="block text-xs text-gray-400 mb-1.5 uppercase tracking-wide">Script to Speak</label>
          <textarea
            value={text}
            onChange={e => setText(e.target.value)}
            rows={4}
            placeholder="Type your script here…"
            className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                       focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500 resize-none"
          />
        </div>

        {/* Sample buttons */}
        <div>
          <p className="text-xs text-gray-500 mb-2">Sample scripts:</p>
          <div className="flex flex-wrap gap-2">
            {samples.map((s, i) => (
              <button key={i} onClick={() => setText(s)}
                className="text-xs bg-gray-700 hover:bg-gray-600 text-gray-300
                           px-2.5 py-1 rounded-lg transition-colors truncate max-w-xs">
                {s.slice(0, 40)}…
              </button>
            ))}
          </div>
        </div>

        {error && (
          <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{error}</p>
        )}

        <div className="flex gap-3">
          <button onClick={generate} disabled={loading || !text.trim()}
            className="flex-1 bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                       disabled:cursor-not-allowed text-white font-semibold py-2.5
                       rounded-lg transition-colors text-sm">
            {loading ? 'Generating…' : '♪ Preview TTS'}
          </button>
          <button onClick={testClassify} disabled={loading || !text.trim()}
            className="px-4 bg-gray-700 hover:bg-gray-600 disabled:opacity-40
                       disabled:cursor-not-allowed text-gray-300 text-sm
                       py-2.5 rounded-lg transition-colors">
            Test Intent
          </button>
        </div>
      </div>

      {/* Audio player */}
      {audioUrl && (
        <div className="bg-gray-800 rounded-xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs text-gray-400 uppercase tracking-wide">Playback</p>
            <span className="text-xs text-gray-500 font-mono">{voice}</span>
          </div>
          <audio ref={audioRef} controls src={audioUrl}
            className="w-full" style={{ colorScheme: 'dark' }} />
        </div>
      )}

      {/* History */}
      {history.length > 0 && (
        <div className="bg-gray-800 rounded-xl p-4 space-y-3">
          <p className="text-xs text-gray-400 uppercase tracking-wide">Recent Previews</p>
          <div className="space-y-2">
            {history.map(item => (
              <div key={item.id} className="flex items-center gap-3">
                <audio controls src={item.url} className="flex-1 h-8"
                  style={{ colorScheme: 'dark' }} />
                <div className="min-w-0">
                  <p className="text-xs text-gray-500 truncate max-w-[140px]">{item.text}</p>
                  <p className="text-[10px] text-gray-600 truncate max-w-[140px]">{item.voice}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Voice command log */}
      <VoiceLog />
    </div>
  )
}

function VoiceLog() {
  const [log, setLog]     = useState(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const res = await fetch('/api/voice/history')
      const data = await res.json()
      setLog(data.history)
    } catch (_) {} finally { setLoading(false) }
  }

  return (
    <div className="bg-gray-800 rounded-xl p-4 space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-xs text-gray-400 uppercase tracking-wide">Voice Command Log</p>
        <button onClick={load} disabled={loading}
          className="text-xs text-emerald-400 hover:text-emerald-300 disabled:opacity-40 transition-colors">
          {loading ? 'Loading…' : 'Load'}
        </button>
      </div>
      {log && (
        log.length === 0
          ? <p className="text-xs text-gray-600">No voice commands yet.</p>
          : <div className="space-y-2 max-h-48 overflow-y-auto">
              {log.map(row => (
                <div key={row.id} className="text-xs border-b border-gray-700 pb-2">
                  <p className="text-white">{row.transcript}</p>
                  <p className="text-gray-500">{row.intent} · {row.created_at?.slice(0,16)}</p>
                </div>
              ))}
            </div>
      )}
    </div>
  )
}
