import { useState, useEffect } from 'react'

function fmt(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 ** 2).toFixed(1)} MB`
}

function ClipSearch() {
  const [query,   setQuery]   = useState('')
  const [clips,   setClips]   = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')

  const search = async () => {
    if (!query.trim()) return
    setLoading(true); setError(''); setClips(null)
    try {
      const res  = await fetch(`/api/video/search-clips?query=${encodeURIComponent(query)}&limit=3`)
      if (!res.ok) {
        let msg = 'Search failed'
        try { const err = await res.json(); msg = err.detail || msg } catch {}
        throw new Error(msg)
      }
      const data = await res.json()
      setClips(data.clips)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="bg-gray-800 rounded-xl p-5 space-y-4">
      <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wide">
        Pexels Clip Search
      </h2>
      <div className="flex gap-2">
        <input
          value={query}
          onChange={e => setQuery(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && search()}
          placeholder="tropical beach, job interview, family…"
          className="flex-1 bg-gray-700 text-white text-sm rounded-lg px-3 py-2
                     outline-none focus:ring-2 focus:ring-emerald-500 placeholder-gray-600"
        />
        <button onClick={search} disabled={loading || !query.trim()}
          className="bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                     disabled:cursor-not-allowed text-white text-sm px-4
                     rounded-lg transition-colors">
          {loading ? '…' : 'Search'}
        </button>
      </div>

      {error && (
        <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{error}</p>
      )}

      {clips && clips.length === 0 && (
        <p className="text-xs text-gray-600">No clips found. Try a different query.</p>
      )}

      {clips && clips.length > 0 && (
        <div className="grid grid-cols-3 gap-3">
          {clips.map(clip => (
            <div key={clip.id} className="bg-gray-900/60 rounded-lg overflow-hidden">
              <video
                src={clip.url}
                className="w-full aspect-video object-cover"
                muted
                loop
                autoPlay
              />
              <div className="px-2 py-1.5">
                <p className="text-xs text-gray-500">{clip.width}×{clip.height}</p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}


function AssemblePanel() {
  const [taskId,    setTaskId]    = useState('')
  const [pillar,    setPillar]    = useState('KALIKASAN_PALAWAN')
  const [loading,   setLoading]   = useState(false)
  const [result,    setResult]    = useState(null)
  const [error,     setError]     = useState('')

  const PILLARS = [
    'BALITA_NGAYON','JOB_ALERT','OFW_PAMILYA',
    'LUTONG_PALAWAN','HIWAGA_KALIKASAN','KALIKASAN_PALAWAN','GOV_SCHEMES',
  ]

  const assemble = async () => {
    if (!taskId) return
    setLoading(true); setError(''); setResult(null)
    try {
      const res = await fetch('/api/video/assemble', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task_id: Number(taskId), pillar }),
      })
      if (!res.ok) {
        let msg = 'Assembly failed'
        try { const err = await res.json(); msg = err.detail || msg } catch {}
        throw new Error(msg)
      }
      const data = await res.json()
      setResult(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="bg-gray-800 rounded-xl p-5 space-y-4">
      <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wide">
        FFmpeg Video Assembly
      </h2>
      <p className="text-xs text-gray-500">
        Assembles a portrait MP4 from the TTS audio of a completed task.
        Run a pipeline first (Automation → Run Pipeline Now) to generate audio.
      </p>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-xs text-gray-500 mb-1">Task ID</label>
          <input
            type="number"
            value={taskId}
            onChange={e => setTaskId(e.target.value)}
            placeholder="e.g. 42"
            className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2
                       outline-none focus:ring-2 focus:ring-emerald-500 placeholder-gray-600"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Pillar</label>
          <select value={pillar} onChange={e => setPillar(e.target.value)}
            className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2
                       outline-none focus:ring-2 focus:ring-emerald-500 border border-gray-600">
            {PILLARS.map(p => (
              <option key={p} value={p}>{p.replace(/_/g, ' ')}</option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{error}</p>
      )}

      <button onClick={assemble} disabled={loading || !taskId}
        className="w-full bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                   disabled:cursor-not-allowed text-white font-semibold py-2.5
                   rounded-lg transition-colors text-sm">
        {loading ? 'Assembling… (may take up to 60s)' : 'Assemble Video'}
      </button>

      {result && (
        <div className="bg-emerald-950/30 border border-emerald-800/40 rounded-xl p-4 space-y-3">
          <p className="text-sm text-emerald-300 font-medium">Video assembled successfully</p>
          <div className="grid grid-cols-2 gap-2 text-xs text-gray-400">
            <div>
              <p className="text-gray-600">File</p>
              <p className="font-mono text-gray-300">{result.filename}</p>
            </div>
            <div>
              <p className="text-gray-600">Size</p>
              <p className="text-gray-300">{fmt(result.size_bytes)}</p>
            </div>
          </div>
          <a
            href={`/api/video/download/${result.filename}`}
            download
            className="block text-center text-xs bg-gray-700 hover:bg-gray-600
                       text-gray-300 py-2 rounded-lg transition-colors"
          >
            Download MP4
          </a>
        </div>
      )}
    </div>
  )
}


function RecentVideos() {
  const [videos,  setVideos]  = useState(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const res  = await fetch('/api/automation/history?limit=10')
      const data = await res.json()
      const withVideo = (data.history || []).filter(r => {
        try {
          const j = JSON.parse(r.result_json || '{}')
          return !!j.video_path
        } catch { return false }
      })
      setVideos(withVideo)
    } catch (_) {} finally { setLoading(false) }
  }

  return (
    <div className="bg-gray-800 rounded-xl p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wide">
          Recent Videos
        </h2>
        <button onClick={load} disabled={loading}
          className="text-xs text-emerald-400 hover:text-emerald-300 disabled:opacity-40 transition-colors">
          {loading ? 'Loading…' : 'Load'}
        </button>
      </div>

      {videos === null && (
        <p className="text-xs text-gray-600">Click Load to fetch recent pipeline videos.</p>
      )}
      {videos && videos.length === 0 && (
        <p className="text-xs text-gray-600">Walang video pa. Mag-run ng automation pipeline muna.</p>
      )}
      {videos && videos.length > 0 && (
        <div className="space-y-2">
          {videos.map(row => {
            const j = JSON.parse(row.result_json || '{}')
            const filename = j.video_path?.split(/[\\/]/).pop()
            return (
              <div key={row.id}
                className="flex items-center justify-between text-xs border-b border-gray-700 pb-2">
                <div>
                  <p className="text-white font-mono">{filename}</p>
                  <p className="text-gray-500">{row.pillar?.replace(/_/g, ' ')} · task #{row.task_id}</p>
                </div>
                {filename && (
                  <a href={`/api/video/download/${filename}`} download
                    className="text-emerald-400 hover:text-emerald-300 transition-colors">
                    Download
                  </a>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}


export default function VideoStudio() {
  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Video Studio</h1>
        <p className="text-sm text-gray-400 mt-1">
          Pexels stock clips + edge-tts audio + FFmpeg assembly → Instagram Reel (1080×1920).
        </p>
      </div>

      <ClipSearch />
      <AssemblePanel />
      <RecentVideos />

      <div className="bg-gray-800/50 rounded-xl p-4">
        <p className="text-xs text-gray-500 leading-relaxed">
          <span className="text-gray-400 font-medium">How the pipeline uses this:</span> The
          Automation pipeline automatically searches Pexels, downloads a clip, generates TTS with
          word timestamps, assembles the video, and posts to Instagram. Use this page to manually
          test clip search or re-assemble a video for a specific task.
        </p>
      </div>
    </div>
  )
}
