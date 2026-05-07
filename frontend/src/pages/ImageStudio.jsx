import { useState } from 'react'

const PILLARS = [
  'BALITA_NGAYON','JOB_ALERT','OFW_PAMILYA',
  'LUTONG_PALAWAN','HIWAGA_KALIKASAN','KALIKASAN_PALAWAN','GOV_SCHEMES',
]

const PILLAR_LABEL = {
  BALITA_NGAYON:     'Balita Ngayon',
  JOB_ALERT:         'Job Alert',
  OFW_PAMILYA:       'OFW Pamilya',
  LUTONG_PALAWAN:    'Lutong Palawan',
  HIWAGA_KALIKASAN:  'Hiwaga ng Kalikasan',
  KALIKASAN_PALAWAN: 'Kalikasan ng Palawan',
  GOV_SCHEMES:       "Gov't Schemes",
}

export default function ImageStudio() {
  const [pillar,   setPillar]   = useState('KALIKASAN_PALAWAN')
  const [prompt,   setPrompt]   = useState('')
  const [loading,  setLoading]  = useState(false)
  const [imageUrl, setImageUrl] = useState(null)
  const [error,    setError]    = useState('')
  const [prompts,  setPrompts]  = useState(null)

  const loadPrompts = async () => {
    try {
      const res  = await fetch('/api/image/prompts')
      const data = await res.json()
      setPrompts(data.prompts)
    } catch (_) {}
  }

  const generate = async () => {
    setLoading(true); setError(''); setImageUrl(null)
    try {
      const body = { pillar }
      if (prompt.trim()) body.prompt = prompt.trim()
      const res = await fetch('/api/image/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Generation failed')
      }
      const blob = await res.blob()
      setImageUrl(URL.createObjectURL(blob))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const download = () => {
    if (!imageUrl) return
    const a = document.createElement('a')
    a.href = imageUrl
    a.download = `${pillar}_${Date.now()}.jpg`
    a.click()
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Image Studio</h1>
        <p className="text-sm text-gray-400 mt-1">
          AI-generated background images via Pollinations.ai — no API key required.
        </p>
      </div>

      {/* Controls */}
      <div className="bg-gray-800 rounded-xl p-5 space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-xs text-gray-400 mb-1.5 uppercase tracking-wide">Pillar</label>
            <select value={pillar} onChange={e => setPillar(e.target.value)}
              className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2
                         outline-none focus:ring-2 focus:ring-emerald-500 border border-gray-600">
              {PILLARS.map(p => (
                <option key={p} value={p}>{PILLAR_LABEL[p]}</option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button onClick={loadPrompts}
              className="w-full text-xs text-emerald-400 hover:text-emerald-300
                         bg-gray-700 hover:bg-gray-600 py-2 px-3 rounded-lg transition-colors">
              View Default Prompts
            </button>
          </div>
        </div>

        {prompts && prompts[pillar] && (
          <div className="bg-gray-900/60 rounded-lg px-3 py-2">
            <p className="text-xs text-gray-500 mb-1">Default prompt for {PILLAR_LABEL[pillar]}:</p>
            <p className="text-xs text-gray-300 leading-relaxed">{prompts[pillar]}</p>
          </div>
        )}

        <div>
          <label className="block text-xs text-gray-400 mb-1.5 uppercase tracking-wide">
            Custom Prompt <span className="text-gray-600 normal-case">(optional — overrides default)</span>
          </label>
          <textarea
            value={prompt}
            onChange={e => setPrompt(e.target.value)}
            rows={3}
            placeholder="Leave blank to use the pillar default prompt…"
            className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                       focus:ring-2 focus:ring-emerald-500 outline-none
                       placeholder-gray-600 resize-none"
          />
        </div>

        {error && (
          <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{error}</p>
        )}

        <button onClick={generate} disabled={loading}
          className="w-full bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                     disabled:cursor-not-allowed text-white font-semibold py-2.5
                     rounded-lg transition-colors text-sm">
          {loading ? 'Generating… (up to 30s)' : 'Generate Image'}
        </button>
      </div>

      {/* Preview */}
      {imageUrl && (
        <div className="bg-gray-800 rounded-xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs text-gray-400 uppercase tracking-wide">Preview</p>
            <div className="flex gap-2">
              <button onClick={download}
                className="text-xs bg-gray-700 hover:bg-gray-600 text-gray-300
                           px-3 py-1.5 rounded-lg transition-colors">
                Download
              </button>
              <button onClick={generate} disabled={loading}
                className="text-xs bg-emerald-700 hover:bg-emerald-600 disabled:opacity-40
                           text-white px-3 py-1.5 rounded-lg transition-colors">
                Regenerate
              </button>
            </div>
          </div>

          <div className="flex justify-center">
            <div className="relative" style={{ width: 270, height: 480 }}>
              <img
                src={imageUrl}
                alt="Generated background"
                className="w-full h-full object-cover rounded-xl"
              />
              <div className="absolute bottom-3 left-0 right-0 text-center">
                <span className="text-xs bg-black/60 text-white px-2 py-1 rounded-full">
                  {PILLAR_LABEL[pillar]} · 1080×1920
                </span>
              </div>
            </div>
          </div>

          <p className="text-xs text-gray-600 text-center">
            Portrait 9:16 — optimised for Instagram Reels and Stories
          </p>
        </div>
      )}

      <div className="bg-gray-800/50 rounded-xl p-4">
        <p className="text-xs text-gray-500 leading-relaxed">
          <span className="text-gray-400 font-medium">How images are used:</span> The Automation
          pipeline generates a background image for each post. For Reels, the image is the fallback
          when no Pexels clip is available. For Job Alert posts, the image is always the primary media.
        </p>
      </div>
    </div>
  )
}
