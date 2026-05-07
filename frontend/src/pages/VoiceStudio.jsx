import { useState, useRef } from 'react'

const VOICE = 'fil-PH-BlessicaNeural'
const SAMPLE_SCRIPTS = [
  "Hoy! May bagong trabaho sa Puerto Princesa. Ang DOLE ay may job fair ngayong Sabado.",
  "Alam ba ninyo na ang Palawan ay isa sa mga pinaka-biodiversity rich na lugar sa buong mundo?",
  "Para sa ating mga kababayan sa ibang bansa — mahal kayo ng Palawan.",
  "Ang Palawan ay hindi lang lugar — ito ang ating kinabukasan.",
]

export default function VoiceStudio() {
  const [text, setText]         = useState('')
  const [loading, setLoading]   = useState(false)
  const [error, setError]       = useState('')
  const [audioUrl, setAudioUrl] = useState(null)
  const [history, setHistory]   = useState([])
  const audioRef = useRef(null)

  const generate = async () => {
    if (!text.trim()) return
    setLoading(true); setError(''); setAudioUrl(null)
    try {
      const res = await fetch('/api/voice/tts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      })
      if (!res.ok) {
        let msg = 'TTS failed'
        try { const err = await res.json(); msg = err.detail || msg } catch {}
        throw new Error(msg)
      }
      const blob = await res.blob()
      const url  = URL.createObjectURL(blob)
      setAudioUrl(url)
      setHistory(h => [{ text: text.slice(0, 60), url, id: Date.now() }, ...h.slice(0, 9)])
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
          Preview TTS output using <span className="font-mono text-emerald-400">{VOICE}</span>.
          Test voice commands using the intent classifier.
        </p>
      </div>

      {/* TTS input */}
      <div className="bg-gray-800 rounded-xl p-5 space-y-4">
        <div>
          <label className="block text-xs text-gray-400 mb-1.5 uppercase tracking-wide">Script to Speak</label>
          <textarea
            value={text}
            onChange={e => setText(e.target.value)}
            rows={4}
            placeholder="I-type ang Taglish script dito…"
            className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                       focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500 resize-none"
          />
        </div>

        {/* Sample buttons */}
        <div>
          <p className="text-xs text-gray-500 mb-2">Sample scripts:</p>
          <div className="flex flex-wrap gap-2">
            {SAMPLE_SCRIPTS.map((s, i) => (
              <button key={i} onClick={() => setText(s)}
                className="text-xs bg-gray-700 hover:bg-gray-600 text-gray-300
                           px-2.5 py-1 rounded-lg transition-colors truncate max-w-xs">
                {s.slice(0, 35)}…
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
          <p className="text-xs text-gray-400 uppercase tracking-wide">Playback</p>
          <audio ref={audioRef} controls src={audioUrl}
            className="w-full" style={{ colorScheme: 'dark' }} />
          <p className="text-xs text-gray-500">{VOICE} · MP3</p>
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
                <p className="text-xs text-gray-500 truncate max-w-[160px]">{item.text}</p>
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
          ? <p className="text-xs text-gray-600">Wala pang voice commands.</p>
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
