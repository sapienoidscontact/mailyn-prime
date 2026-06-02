import { useState, useEffect } from 'react'
import { useAccount } from '../contexts/AccountContext'

const LANGUAGES = [
  { value: 'tl', label: 'Taglish (Filipino)' },
  { value: 'en', label: 'English' },
  { value: 'es', label: 'Spanish' },
  { value: 'id', label: 'Indonesian' },
]

// Fallback lookups — empty; custom pillar strings display as-is
const PILLAR_LABEL = {}
const PILLAR_COLOR = {}

// ── Background Studio tab ─────────────────────────────────────────────────────

function BackgroundTab() {
  const { active } = useAccount()
  const accountPillars = (active?.pillars || []).map(p => ({ id: p, label: p }))

  const [pillar,   setPillar]   = useState(() => active?.pillars?.[0] || '')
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
      if (!res.ok) { const err = await res.json(); throw new Error(err.detail || 'Generation failed') }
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
    <div className="space-y-6">
      <div className="bg-gray-800 rounded-xl p-5 space-y-4">
        <div className="space-y-2">
          <div className="flex gap-3 items-end">
            <div className="flex-1">
              <label className="block text-xs text-gray-400 mb-1.5 uppercase tracking-wide">Category / Niche</label>
              <input value={pillar} onChange={e => setPillar(e.target.value)}
                placeholder="e.g. Nature & wildlife, Travel, Tech, Food, Finance…"
                className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2
                           outline-none focus:ring-2 focus:ring-emerald-500 border border-gray-600
                           placeholder-gray-600" />
            </div>
            <button onClick={loadPrompts}
              className="flex-shrink-0 text-xs text-emerald-400 hover:text-emerald-300
                         bg-gray-700 hover:bg-gray-600 py-2 px-3 rounded-lg transition-colors whitespace-nowrap">
              View Default Prompts
            </button>
          </div>
          {accountPillars.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {accountPillars.map(p => (
                <button key={p.id}
                  onClick={() => setPillar(p.id)}
                  className={`text-xs px-2.5 py-1 rounded-full border transition-all
                    ${pillar === p.id || pillar === p.label
                      ? 'bg-emerald-900/40 border-emerald-500 text-emerald-300'
                      : 'bg-gray-700/60 border-gray-700 text-gray-400 hover:border-gray-500 hover:text-gray-200'}`}>
                  {p.label}
                </button>
              ))}
            </div>
          )}
        </div>

        {prompts && prompts[pillar] && (
          <div className="bg-gray-900/60 rounded-lg px-3 py-2">
            <p className="text-xs text-gray-500 mb-1">Default prompt for {PILLAR_LABEL[pillar]}:</p>
            <p className="text-xs text-gray-300 leading-relaxed">{prompts[pillar]}</p>
          </div>
        )}

        <div>
          <label className="block text-xs text-gray-400 mb-1.5 uppercase tracking-wide">
            Custom Prompt <span className="text-gray-600 normal-case">(optional)</span>
          </label>
          <textarea value={prompt} onChange={e => setPrompt(e.target.value)} rows={3}
            placeholder="Leave blank to use the pillar default prompt…"
            className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                       focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-600 resize-none" />
        </div>

        {error && <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{error}</p>}

        <button onClick={generate} disabled={loading}
          className="w-full bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                     disabled:cursor-not-allowed text-white font-semibold py-2.5
                     rounded-lg transition-colors text-sm">
          {loading ? 'Generating… (up to 30s)' : 'Generate Image'}
        </button>
      </div>

      {imageUrl && (
        <div className="bg-gray-800 rounded-xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs text-gray-400 uppercase tracking-wide">Preview</p>
            <div className="flex gap-2">
              <button onClick={download}
                className="text-xs bg-gray-700 hover:bg-gray-600 text-gray-300 px-3 py-1.5 rounded-lg transition-colors">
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
              <img src={imageUrl} alt="Generated background"
                className="w-full h-full object-cover rounded-xl" />
              <div className="absolute bottom-3 left-0 right-0 text-center">
                <span className="text-xs bg-black/60 text-white px-2 py-1 rounded-full">
                  {PILLAR_LABEL[pillar] || pillar} · 1080×1920
                </span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

// ── News Card tab ─────────────────────────────────────────────────────────────

const STEPS = { FEED: 'feed', EXTRACT: 'extract', PREVIEW: 'preview', RESULT: 'result' }

function NewsCardTab() {
  const { active } = useAccount()

  const [step,        setStep]       = useState(STEPS.FEED)
  const [language,    setLanguage]   = useState(() => active?.language || 'en')

  // Sync language when active account changes
  useEffect(() => {
    if (active) setLanguage(active.language || 'en')
  }, [active?.id])
  const [articles,    setArticles]   = useState([])
  const [feedLoading, setFeedLoading] = useState(false)
  const [feedError,   setFeedError]  = useState('')

  const [selected,     setSelected]     = useState(null)
  const [extracted,    setExtracted]    = useState(null)
  const [extracting,   setExtracting]   = useState(false)
  const [extractError, setExtractError] = useState('')

  // Editable card fields
  const [headline,  setHeadline]  = useState('')
  const [bullets,   setBullets]   = useState(['', '', '', ''])
  const [bgPrompt,  setBgPrompt]  = useState('')
  const [pillar,    setPillar]    = useState('')
  const [caption,   setCaption]   = useState('')

  const [cardUrl,      setCardUrl]      = useState(null)
  const [composing,    setComposing]    = useState(false)
  const [composeError, setComposeError] = useState('')

  const [posting,    setPosting]    = useState(false)
  const [postResult, setPostResult] = useState(null)

  // ── Load news feed ──────────────────────────────────────────────────────────
  const loadFeed = async () => {
    setFeedLoading(true); setFeedError(''); setArticles([])
    try {
      const res  = await fetch('/api/news/feed')
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to fetch news')
      setArticles(data.articles || [])
    } catch (e) {
      setFeedError(e.message)
    } finally {
      setFeedLoading(false)
    }
  }

  // ── Select article → AI extracts everything including caption ──────────────
  const selectArticle = async (article) => {
    setSelected(article)
    setExtracted(null); setExtractError('')
    setStep(STEPS.EXTRACT)
    setExtracting(true)
    try {
      const res = await fetch('/api/image/news-card/extract', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title:      article.title,
          summary:    article.summary || '',
          source:     article.source  || '',
          language,
          account_id: active?.id,
        }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Extraction failed')
      setExtracted(data)
      setHeadline(data.headline || '')
      setBullets([
        data.bullets?.[0] || '',
        data.bullets?.[1] || '',
        data.bullets?.[2] || '',
        data.bullets?.[3] || '',
      ])
      setBgPrompt(data.bg_prompt || '')
      setPillar(data.pillar || '')
      setCaption(data.caption || '')   // AI-written caption, pre-filled
    } catch (e) {
      setExtractError(e.message)
    } finally {
      setExtracting(false)
    }
  }

  const activeBullets = () => bullets.filter(b => b.trim())

  // ── Compose card image ──────────────────────────────────────────────────────
  const composeCard = async () => {
    setComposing(true); setComposeError(''); setCardUrl(null)
    try {
      const res = await fetch('/api/image/news-card/compose', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pillar,
          headline:  headline.trim(),
          bullets:   activeBullets(),
          bg_prompt: bgPrompt.trim() || undefined,
        }),
      })
      if (!res.ok) { const err = await res.json(); throw new Error(err.detail || 'Compose failed') }
      const blob = await res.blob()
      setCardUrl(URL.createObjectURL(blob))
      setStep(STEPS.PREVIEW)
    } catch (e) {
      setComposeError(e.message)
    } finally {
      setComposing(false)
    }
  }

  const downloadCard = () => {
    if (!cardUrl) return
    const a = document.createElement('a')
    a.href = cardUrl; a.download = `NewsCard_${pillar}_${Date.now()}.jpg`; a.click()
  }

  // ── Auto-upload + post to Instagram ────────────────────────────────────────
  const postToInstagram = async () => {
    setPosting(true); setPostResult(null)
    try {
      const res = await fetch('/api/image/news-card/post', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pillar,
          headline:  headline.trim(),
          bullets:   activeBullets(),
          bg_prompt: bgPrompt.trim() || undefined,
          caption:   caption.trim(),
        }),
      })
      const data = await res.json()
      setPostResult(data)
      setStep(STEPS.RESULT)
    } catch (e) {
      setPostResult({ success: false, error: e.message })
      setStep(STEPS.RESULT)
    } finally {
      setPosting(false)
    }
  }

  const reset = () => {
    setStep(STEPS.FEED); setSelected(null); setExtracted(null)
    setCardUrl(null); setPostResult(null); setCaption('')
    setHeadline(''); setBullets(['','','','']); setBgPrompt('')
  }

  // ── Render ──────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-5">

      {/* Step 1 — News Feed */}
      {step === STEPS.FEED && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <div className="flex items-center gap-3">
              <p className="text-sm text-gray-400">Pick a news article to turn into an image post.</p>
              <select value={language} onChange={e => setLanguage(e.target.value)}
                className="bg-gray-700 border border-gray-600 text-white text-xs rounded-lg
                           px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-emerald-500">
                {LANGUAGES.map(l => <option key={l.value} value={l.value}>{l.label}</option>)}
              </select>
            </div>
            <button onClick={loadFeed} disabled={feedLoading}
              className="text-xs bg-emerald-700 hover:bg-emerald-600 disabled:opacity-50
                         text-white px-4 py-2 rounded-lg transition-colors font-medium">
              {feedLoading ? 'Fetching…' : articles.length ? 'Refresh Feed' : 'Load News Feed'}
            </button>
          </div>

          {feedError && (
            <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{feedError}</p>
          )}

          {articles.length > 0 && (
            <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
              {articles.map(a => (
                <button key={a.id} onClick={() => selectArticle(a)}
                  className="w-full text-left bg-gray-800 hover:bg-gray-750 border border-gray-700
                             hover:border-emerald-600 rounded-xl p-4 transition-all group">
                  <p className="text-white text-sm font-medium leading-snug group-hover:text-emerald-300
                                transition-colors line-clamp-2">{a.title}</p>
                  {a.summary && (
                    <p className="text-gray-500 text-xs mt-1.5 line-clamp-2">{a.summary}</p>
                  )}
                  <div className="flex items-center gap-3 mt-2">
                    <span className="text-xs text-gray-600">{a.source}</span>
                    <span className="text-xs text-emerald-600 opacity-0 group-hover:opacity-100 transition-opacity">
                      → Select
                    </span>
                  </div>
                </button>
              ))}
            </div>
          )}

          {!feedLoading && articles.length === 0 && (
            <div className="bg-gray-800/50 rounded-xl p-8 text-center">
              <p className="text-gray-500 text-sm">Click "Load News Feed" to fetch the latest articles.</p>
            </div>
          )}
        </div>
      )}

      {/* Step 2 — Edit card content + caption */}
      {step === STEPS.EXTRACT && (
        <div className="space-y-4">
          <div className="flex items-center gap-3">
            <button onClick={() => setStep(STEPS.FEED)}
              className="text-xs text-gray-400 hover:text-white transition-colors">← Back</button>
            <span className="text-xs text-gray-600">|</span>
            <p className="text-xs text-gray-500 line-clamp-1">{selected?.title}</p>
          </div>

          {extracting && (
            <div className="bg-gray-800 rounded-xl p-8 text-center space-y-3">
              <div className="w-7 h-7 border-2 border-emerald-500 border-t-transparent rounded-full
                              animate-spin mx-auto" />
              <p className="text-sm text-gray-400">AI writing headline, bullets, and caption…</p>
            </div>
          )}

          {extractError && (
            <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{extractError}</p>
          )}

          {!extracting && extracted && (
            <div className="space-y-4">

              {/* Card content */}
              <div className="bg-gray-800 rounded-xl p-5 space-y-4">
                <p className="text-xs text-gray-400 uppercase tracking-wide font-medium">Card Content</p>

                <div>
                  <label className="block text-xs text-gray-500 mb-1.5">Category / Pillar</label>
                  <input value={pillar} onChange={e => setPillar(e.target.value)}
                    placeholder="e.g. Balita Ngayon, Job Alert, Travel, Food…"
                    className="w-full bg-gray-700 text-white text-sm rounded-lg px-3 py-2
                               outline-none focus:ring-2 focus:ring-emerald-500 border border-gray-600
                               placeholder-gray-600" />
                  {active?.pillars?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      {active.pillars.map(p => (
                        <button key={p}
                          onClick={() => setPillar(p)}
                          className={`text-xs px-2.5 py-1 rounded-full border transition-all
                            ${pillar === p
                              ? 'bg-emerald-900/40 border-emerald-500 text-emerald-300'
                              : 'bg-gray-700/60 border-gray-700 text-gray-400 hover:border-gray-500 hover:text-gray-200'}`}>
                          {p}
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <label className="block text-xs text-gray-500 mb-1.5">Headline (appears on image)</label>
                  <input value={headline} onChange={e => setHeadline(e.target.value)}
                    className="w-full bg-gray-700 text-white rounded-lg px-3 py-2 text-sm font-bold
                               focus:ring-2 focus:ring-emerald-500 outline-none tracking-wide"
                    placeholder="HEADLINE DITO…" />
                </div>

                <div>
                  <label className="block text-xs text-gray-500 mb-1.5">
                    Bullet Points <span className="text-gray-600">(up to 4)</span>
                  </label>
                  <div className="space-y-2">
                    {bullets.map((b, i) => (
                      <div key={i} className="flex items-center gap-2">
                        <span className={`w-2 h-2 rounded-full flex-shrink-0 ${PILLAR_COLOR[pillar] ?? 'bg-emerald-600'}`} />
                        <input value={b}
                          onChange={e => { const n=[...bullets]; n[i]=e.target.value; setBullets(n) }}
                          className="flex-1 bg-gray-700 text-white rounded-lg px-3 py-1.5 text-sm
                                     focus:ring-2 focus:ring-emerald-500 outline-none"
                          placeholder={`Bullet ${i+1}…`} />
                      </div>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-xs text-gray-500 mb-1.5">
                    Background image hint <span className="text-gray-600">(optional)</span>
                  </label>
                  <input value={bgPrompt} onChange={e => setBgPrompt(e.target.value)}
                    className="w-full bg-gray-700 text-white rounded-lg px-3 py-2 text-sm
                               focus:ring-2 focus:ring-emerald-500 outline-none"
                    placeholder="e.g. earthquake Philippines dramatic aerial photo" />
                </div>
              </div>

              {/* AI-written caption */}
              <div className="bg-gray-800 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <p className="text-xs text-gray-400 uppercase tracking-wide font-medium">
                    Instagram Caption
                  </p>
                  <span className="text-xs text-emerald-500 bg-emerald-900/30 px-2 py-0.5 rounded-full">
                    AI written · editable
                  </span>
                </div>
                <textarea value={caption} onChange={e => setCaption(e.target.value)} rows={8}
                  className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                             focus:ring-2 focus:ring-emerald-500 outline-none resize-none leading-relaxed"
                  placeholder="Caption will appear here after AI extraction…" />
                <p className="text-xs text-gray-600">{caption.length} characters</p>
              </div>

              {composeError && (
                <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{composeError}</p>
              )}

              <button onClick={composeCard}
                disabled={composing || !headline.trim() || activeBullets().length === 0}
                className="w-full bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                           disabled:cursor-not-allowed text-white font-semibold py-3
                           rounded-xl transition-colors text-sm">
                {composing ? 'Generating image… (20–40s)' : 'Generate News Card →'}
              </button>
            </div>
          )}
        </div>
      )}

      {/* Step 3 — Preview + post */}
      {step === STEPS.PREVIEW && (
        <div className="space-y-5">
          <div className="flex items-center gap-3">
            <button onClick={() => setStep(STEPS.EXTRACT)}
              className="text-xs text-gray-400 hover:text-white transition-colors">← Edit</button>
          </div>

          {/* Card image */}
          <div className="bg-gray-800 rounded-xl p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className={`text-xs text-white px-2 py-0.5 rounded-full ${PILLAR_COLOR[pillar] ?? 'bg-emerald-600'}`}>
                  {PILLAR_LABEL[pillar] || pillar}
                </span>
                <p className="text-xs text-gray-500">1080×1080 · Feed Post</p>
              </div>
              <div className="flex gap-2">
                <button onClick={downloadCard}
                  className="text-xs bg-gray-700 hover:bg-gray-600 text-gray-300 px-3 py-1.5 rounded-lg transition-colors">
                  Download
                </button>
                <button onClick={composeCard} disabled={composing}
                  className="text-xs bg-gray-700 hover:bg-gray-600 disabled:opacity-40 text-white
                             px-3 py-1.5 rounded-lg transition-colors">
                  {composing ? '…' : 'Regenerate'}
                </button>
              </div>
            </div>

            {cardUrl && (
              <div className="flex justify-center">
                <img src={cardUrl} alt="News card"
                  className="rounded-xl shadow-lg"
                  style={{ width: 324, height: 324, objectFit: 'cover' }} />
              </div>
            )}
          </div>

          {/* Caption (still editable here too) */}
          <div className="bg-gray-800 rounded-xl p-5 space-y-3">
            <label className="block text-xs text-gray-400 uppercase tracking-wide font-medium">
              Instagram Caption
            </label>
            <textarea value={caption} onChange={e => setCaption(e.target.value)} rows={7}
              className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                         focus:ring-2 focus:ring-emerald-500 outline-none resize-none leading-relaxed"
              placeholder="Caption…" />
            <p className="text-xs text-gray-600">{caption.length} characters</p>
          </div>

          {/* Post button — auto-uploads to catbox.moe, no PUBLIC_BASE_URL needed */}
          <button onClick={postToInstagram} disabled={posting}
            className="w-full bg-gradient-to-r from-purple-600 to-pink-600
                       hover:from-purple-500 hover:to-pink-500
                       disabled:from-gray-600 disabled:to-gray-600
                       disabled:cursor-not-allowed text-white font-bold py-3.5
                       rounded-xl transition-all text-sm">
            {posting
              ? 'Uploading & posting…'
              : 'Post to Instagram'}
          </button>

          <p className="text-xs text-gray-600 text-center">
            Image is automatically uploaded to a public host before posting.
            You can also download it and post manually.
          </p>
        </div>
      )}

      {/* Step 4 — Result */}
      {step === STEPS.RESULT && postResult && (
        <div className="space-y-4">
          {postResult.success ? (
            <div className="bg-emerald-900/30 border border-emerald-600/40 rounded-xl p-6 text-center space-y-2">
              <p className="text-3xl">✅</p>
              <p className="text-emerald-400 font-bold text-lg">Posted to Instagram!</p>
              {postResult.post_id && (
                <p className="text-xs text-gray-400">Post ID: {postResult.post_id}</p>
              )}
              {postResult.public_url && (
                <p className="text-xs text-gray-500 break-all">Image: {postResult.public_url}</p>
              )}
            </div>
          ) : (
            <div className="bg-red-900/20 border border-red-600/30 rounded-xl p-5 space-y-3">
              <p className="text-red-400 text-sm font-semibold">
                {postResult.manual_post_required ? 'Manual Post Required' : 'Post Failed'}
              </p>
              <p className="text-gray-400 text-xs leading-relaxed">
                {postResult.reason || postResult.error || 'Unknown error'}
              </p>
              {postResult.public_url && (
                <div className="bg-gray-800 rounded-lg px-3 py-2">
                  <p className="text-xs text-gray-500">Image uploaded to:</p>
                  <p className="text-xs text-emerald-400 break-all mt-0.5">{postResult.public_url}</p>
                </div>
              )}
              <button onClick={downloadCard}
                className="w-full bg-gray-700 hover:bg-gray-600 text-white font-semibold
                           py-2.5 rounded-lg transition-colors text-sm">
                Download Card
              </button>
            </div>
          )}

          {cardUrl && (
            <div className="flex justify-center">
              <img src={cardUrl} alt="News card"
                className="rounded-xl shadow"
                style={{ width: 270, height: 270, objectFit: 'cover' }} />
            </div>
          )}

          <button onClick={reset}
            className="w-full bg-gray-700 hover:bg-gray-600 text-white font-semibold
                       py-2.5 rounded-xl transition-colors text-sm">
            Create Another Card
          </button>
        </div>
      )}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function ImageStudio() {
  const { active } = useAccount()
  const [tab, setTab] = useState('newscard')

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Image Studio</h1>
        <p className="text-sm text-gray-400 mt-1">
          Create news image posts or generate background images for Reels.
          {active && <span className="ml-2 text-emerald-400 font-medium">· {active.name}</span>}
        </p>
      </div>

      {/* Tab bar */}
      <div className="flex gap-1 bg-gray-800/60 p-1 rounded-xl">
        <button onClick={() => setTab('newscard')}
          className={`flex-1 py-2 px-4 rounded-lg text-sm font-medium transition-colors
            ${tab === 'newscard'
              ? 'bg-emerald-600 text-white'
              : 'text-gray-400 hover:text-white'}`}>
          News Card Post
        </button>
        <button onClick={() => setTab('background')}
          className={`flex-1 py-2 px-4 rounded-lg text-sm font-medium transition-colors
            ${tab === 'background'
              ? 'bg-emerald-600 text-white'
              : 'text-gray-400 hover:text-white'}`}>
          Background Image
        </button>
      </div>

      {tab === 'newscard'   && <NewsCardTab />}
      {tab === 'background' && <BackgroundTab />}
    </div>
  )
}
