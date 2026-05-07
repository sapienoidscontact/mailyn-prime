import { useState } from 'react'

const PILLARS = [
  { value: 'BALITA_NGAYON',     label: 'Balita Ngayon',       character: 'Manong Ronnie' },
  { value: 'JOB_ALERT',         label: 'Job Alert',           character: 'Ate Cita'      },
  { value: 'OFW_PAMILYA',       label: 'OFW Pamilya',         character: 'Kuya Jun'      },
  { value: 'LUTONG_PALAWAN',    label: 'Lutong Palawan',      character: 'Nanay Mely'    },
  { value: 'HIWAGA_KALIKASAN',  label: 'Hiwaga ng Kalikasan', character: 'Guro Dante'    },
  { value: 'KALIKASAN_PALAWAN', label: 'Kalikasan Palawan',   character: 'Ate Issa'      },
  { value: 'GOV_SCHEMES',       label: 'Gov Schemes',         character: 'Manang Nena'   },
]

const GATE_LABELS = {
  1: 'Factual Accuracy',
  2: 'Name Removal',
  3: 'Political Filter',
  4: 'Cultural & Safety',
  5: 'TTS Readability',
}

const STEPS = [
  { key: 'idle',       label: 'Input'    },
  { key: 'pass1',      label: 'Drafting' },
  { key: 'pass2',      label: 'Checking' },
  { key: 'pass3',      label: 'Caption'  },
  { key: 'done',       label: 'Done'     },
]

// ── Small reusable components ──────────────────────────────────────────────────

function Tab({ id, label, active, onClick, badge }) {
  return (
    <button
      onClick={() => onClick(id)}
      className={`flex items-center gap-1.5 px-4 py-2 text-sm font-medium border-b-2
        transition-colors whitespace-nowrap
        ${active
          ? 'border-emerald-500 text-emerald-400'
          : 'border-transparent text-gray-500 hover:text-gray-300'
        }`}
    >
      {label}
      {badge && (
        <span className={`w-2 h-2 rounded-full ${badge}`} />
      )}
    </button>
  )
}

function SelfCheckRow({ label, value }) {
  return (
    <div className="flex items-center gap-2">
      <span className={`w-2 h-2 rounded-full shrink-0 ${value === true ? 'bg-emerald-400' : 'bg-red-400'}`} />
      <span className="text-xs text-gray-300">{label.replace(/_/g, ' ')}</span>
    </div>
  )
}

function GateRow({ gate, passed }) {
  return (
    <div className={`flex items-center justify-between px-3 py-1.5 rounded-lg text-xs
      ${passed ? 'bg-emerald-900/30 text-emerald-300' : 'bg-red-900/30 text-red-300'}`}>
      <span>Gate {gate} — {GATE_LABELS[gate]}</span>
      <span className="font-mono">{passed ? '✓' : '✗'}</span>
    </div>
  )
}

function IssueCard({ issue }) {
  return (
    <div className="bg-gray-900 rounded-lg p-3 space-y-2">
      <span className="bg-red-800 text-red-200 text-xs px-1.5 py-0.5 rounded">
        Gate {issue.gate} — {GATE_LABELS[issue.gate]}
      </span>
      <p className="text-xs text-gray-500">{issue.reason}</p>
      <div className="grid grid-cols-2 gap-2">
        <div>
          <p className="text-xs text-gray-600 mb-1">Original</p>
          <p className="text-xs text-red-300 bg-red-900/20 rounded p-2 leading-relaxed">{issue.original_text}</p>
        </div>
        <div>
          <p className="text-xs text-gray-600 mb-1">Fixed</p>
          <p className="text-xs text-emerald-300 bg-emerald-900/20 rounded p-2 leading-relaxed">{issue.revised_text}</p>
        </div>
      </div>
    </div>
  )
}

// ── Job metadata panel ─────────────────────────────────────────────────────────

function JobMetaPanel({ jobData }) {
  if (!jobData) return null
  return (
    <div className="space-y-3 border border-amber-700/40 bg-amber-900/10 rounded-xl p-4">
      <div className="flex items-center gap-2">
        <span className="text-xs font-semibold text-amber-400 uppercase tracking-wide">Job Formatter Output</span>
        {jobData.flag_for_review && (
          <span className="bg-red-800 text-red-200 text-xs px-2 py-0.5 rounded-full">⚠ Flagged for Review</span>
        )}
      </div>

      {jobData.flag_for_review && jobData.flag_reason && (
        <p className="text-xs text-red-300 bg-red-900/30 rounded-lg px-3 py-2">{jobData.flag_reason}</p>
      )}

      <div className="grid grid-cols-1 gap-2 text-xs">
        <div>
          <p className="text-gray-500 mb-0.5">Trabaho</p>
          <p className="text-white font-medium">{jobData.job_title_tagalog}</p>
        </div>
        <div>
          <p className="text-gray-500 mb-0.5">Sino ang pwedeng mag-apply</p>
          <p className="text-gray-300">{jobData.who_can_apply}</p>
        </div>
        <div>
          <p className="text-gray-500 mb-0.5">Paano mag-apply</p>
          <p className="text-gray-300">{jobData.how_to_apply}</p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {jobData.deadline && (
          <span className="bg-red-900/40 text-red-300 border border-red-700 text-xs px-2.5 py-1 rounded-full">
            Deadline: {jobData.deadline}
          </span>
        )}
        {jobData.is_free_training && (
          <span className="bg-emerald-900/40 text-emerald-300 border border-emerald-700 text-xs px-2.5 py-1 rounded-full">
            LIBRE na Training
          </span>
        )}
        {jobData.requires_csc_exam && (
          <span className="bg-blue-900/40 text-blue-300 border border-blue-700 text-xs px-2.5 py-1 rounded-full">
            CSC Exam Required
          </span>
        )}
      </div>
    </div>
  )
}

// ── Pass 1 panel ───────────────────────────────────────────────────────────────

function Pass1Panel({ draft, jobData, loading }) {
  if (loading) return <Placeholder text="Generating script…" />
  if (!draft && !jobData) return <Placeholder text="Run the pipeline to generate a script." />

  const script = draft?.script ?? jobData?.formatted_script
  const keywords = draft?.visual_keywords ?? jobData?.visual_keywords

  return (
    <div className="space-y-4">
      {jobData && <JobMetaPanel jobData={jobData} />}

      {!jobData && draft && (
        <div className="flex items-center justify-between">
          <p className="font-semibold text-white">{draft.character_used}</p>
          <span className="text-xs text-gray-400 bg-gray-700 px-2 py-0.5 rounded">{draft.word_count} words</span>
        </div>
      )}

      {script && (
        <div className="bg-gray-900 rounded-lg p-4">
          <p className="text-emerald-300 text-sm leading-relaxed">&ldquo;{script}&rdquo;</p>
        </div>
      )}

      {draft?.hook_word && (
        <div>
          <p className="text-xs text-gray-500 mb-1">Hook Word</p>
          <span className="bg-yellow-700/40 text-yellow-300 text-xs px-2.5 py-1 rounded font-mono">
            {draft.hook_word}
          </span>
        </div>
      )}

      {keywords?.length > 0 && (
        <div>
          <p className="text-xs text-gray-500 mb-1.5">Visual Keywords</p>
          <div className="flex flex-wrap gap-1.5">
            {keywords.map((kw, i) => (
              <span key={i} className="bg-blue-900/50 text-blue-300 text-xs px-2 py-0.5 rounded">{kw}</span>
            ))}
          </div>
        </div>
      )}

      {draft?.self_check && (
        <div>
          <p className="text-xs text-gray-500 mb-2">Self-Check</p>
          <div className="space-y-1">
            {Object.entries(draft.self_check).map(([k, v]) => (
              <SelfCheckRow key={k} label={k} value={v} />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

// ── Pass 2 panel ───────────────────────────────────────────────────────────────

function Pass2Panel({ review, loading }) {
  if (loading) return <Placeholder text="Running 5-gate safety check…" />
  if (!review) return <Placeholder text="Safety check results will appear here." />

  const allGates = [1, 2, 3, 4, 5]
  const verdict = review.verdict

  return (
    <div className="space-y-4">
      <div className={`rounded-lg px-4 py-3 flex items-center justify-between
        ${verdict === 'VERIFIED'
          ? 'bg-emerald-900/40 border border-emerald-700'
          : 'bg-red-900/40 border border-red-700'
        }`}>
        <span className={`font-bold text-sm ${verdict === 'VERIFIED' ? 'text-emerald-300' : 'text-red-300'}`}>
          {verdict === 'VERIFIED' ? '✓ VERIFIED' : '✗ NEEDS REVISION'}
        </span>
        {review.revision_count > 0 && (
          <span className="text-xs text-gray-400">{review.revision_count} revision{review.revision_count !== 1 ? 's' : ''}</span>
        )}
      </div>

      <div className="space-y-1.5">
        {allGates.map(g => (
          <GateRow key={g} gate={g} passed={review.gates_passed?.includes(g)} />
        ))}
      </div>

      {review.issues_found?.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs text-gray-500 uppercase tracking-wide">Issues Found</p>
          {review.issues_found.map((issue, i) => <IssueCard key={i} issue={issue} />)}
        </div>
      )}

      <div>
        <p className="text-xs text-gray-500 mb-1.5">
          Final Script {verdict === 'NEEDS_REVISION' ? '(revised)' : '(unchanged)'}
        </p>
        <div className="bg-gray-900 rounded-lg p-3">
          <p className="text-white text-sm leading-relaxed">&ldquo;{review.verified_script}&rdquo;</p>
        </div>
      </div>
    </div>
  )
}

// ── Pass 3 panel ───────────────────────────────────────────────────────────────

function Pass3Panel({ caption, loading }) {
  const [copied, setCopied] = useState(false)

  const copy = () => {
    navigator.clipboard.writeText(caption.full_caption)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  if (loading) return <Placeholder text="Generating caption and hashtags…" />
  if (!caption) return <Placeholder text="Caption will appear here after the pipeline runs." />

  return (
    <div className="space-y-4">
      {/* Stats */}
      <div className="flex gap-3">
        <div className="bg-gray-900 rounded-lg px-3 py-2 text-center">
          <p className="text-lg font-bold text-white">{caption.caption_char_count}</p>
          <p className="text-xs text-gray-500">chars (max 220)</p>
        </div>
        <div className="bg-gray-900 rounded-lg px-3 py-2 text-center">
          <p className="text-lg font-bold text-emerald-400">{caption.hashtag_count}</p>
          <p className="text-xs text-gray-500">hashtags</p>
        </div>
        <div className={`rounded-lg px-3 py-2 text-center ${
          caption.caption_char_count <= 220
            ? 'bg-emerald-900/30'
            : 'bg-red-900/30'
          }`}>
          <p className={`text-lg font-bold ${caption.caption_char_count <= 220 ? 'text-emerald-400' : 'text-red-400'}`}>
            {caption.caption_char_count <= 220 ? '✓' : '✗'}
          </p>
          <p className="text-xs text-gray-500">char limit</p>
        </div>
      </div>

      {/* Hook */}
      <div>
        <p className="text-xs text-gray-500 mb-1">Hook</p>
        <p className="text-sm text-yellow-300 bg-yellow-900/20 rounded-lg px-3 py-2 leading-relaxed">
          {caption.hook}
        </p>
      </div>

      {/* Body */}
      <div>
        <p className="text-xs text-gray-500 mb-1">Body</p>
        <p className="text-sm text-gray-300 bg-gray-900 rounded-lg px-3 py-2 leading-relaxed">
          {caption.body}
        </p>
      </div>

      {/* CTA */}
      <div>
        <p className="text-xs text-gray-500 mb-1">Call to Action</p>
        <p className="text-sm text-emerald-300 bg-emerald-900/20 rounded-lg px-3 py-2">
          {caption.cta}
        </p>
      </div>

      {/* Hashtags */}
      <div>
        <p className="text-xs text-gray-500 mb-1.5">Hashtags</p>
        <div className="flex flex-wrap gap-1.5">
          {caption.hashtags?.map((tag, i) => (
            <span key={i} className="bg-gray-700 text-gray-300 text-xs px-2 py-0.5 rounded font-mono">
              {tag}
            </span>
          ))}
        </div>
      </div>

      {/* Full caption copy */}
      <div>
        <div className="flex items-center justify-between mb-1">
          <p className="text-xs text-gray-500">Full Caption (ready to paste)</p>
          <button
            onClick={copy}
            className="text-xs text-emerald-400 hover:text-emerald-300 transition-colors"
          >
            {copied ? 'Copied!' : 'Copy'}
          </button>
        </div>
        <pre className="text-xs text-gray-300 bg-gray-900 rounded-lg p-3 whitespace-pre-wrap leading-relaxed max-h-48 overflow-y-auto">
          {caption.full_caption}
        </pre>
      </div>
    </div>
  )
}

function Placeholder({ text }) {
  return (
    <div className="flex items-center justify-center h-48">
      <p className="text-gray-600 text-sm text-center">{text}</p>
    </div>
  )
}

// ── Main ───────────────────────────────────────────────────────────────────────

const JOB_SOURCES = ['DOLE', 'TESDA', 'CSC', 'PESO', 'LGU', 'JobStreet', 'OWWA']

export default function LLMManager() {
  const [pillar, setPillar]           = useState('BALITA_NGAYON')
  const [topic, setTopic]             = useState('')
  const [newsContext, setNewsContext] = useState('')
  const [notes, setNotes]             = useState('')

  // Job mode (shown when pillar = JOB_ALERT)
  const [rawListing, setRawListing] = useState('')
  const [jobSource, setJobSource]   = useState('PESO')

  const [draft, setDraft]     = useState(null)
  const [jobData, setJobData] = useState(null)
  const [review, setReview]   = useState(null)
  const [caption, setCaption] = useState(null)

  const [step, setStep]           = useState('idle')
  const [activeTab, setActiveTab] = useState('pass1')
  const [error, setError]         = useState('')

  const selectedPillar = PILLARS.find(p => p.value === pillar)
  const isJobMode = pillar === 'JOB_ALERT' && rawListing.trim().length > 0
  const isLoading = ['pass1', 'pass2', 'pass3'].includes(step)

  const reset = () => {
    setDraft(null); setJobData(null); setReview(null); setCaption(null)
    setStep('idle'); setError(''); setActiveTab('pass1')
  }

  const handlePillarChange = (val) => {
    setPillar(val)
    reset()
    if (val !== 'JOB_ALERT') setRawListing('')
  }

  // ── Full 3-pass pipeline ────────────────────────────────────────────────────
  const runPipeline = async () => {
    if (isJobMode) {
      await runJobPipeline()
    } else {
      if (!topic.trim()) { setError('Topic is required'); return }
      await runScriptPipeline()
    }
  }

  const runScriptPipeline = async () => {
    reset()
    setStep('pass1')
    try {
      const res = await fetch('/api/llm/pipeline/script', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pillar, topic, news_context: newsContext, additional_notes: notes }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Pipeline failed')
      setDraft(data.draft)
      setReview(data.review)
      setCaption(data.caption)
      setActiveTab('pass3')
      setStep('done')
    } catch (e) {
      setError(e.message)
      setStep('idle')
    }
  }

  const runJobPipeline = async () => {
    reset()
    setStep('pass1')
    try {
      const res = await fetch('/api/llm/pipeline/job', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ raw_listing: rawListing, source: jobSource }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Job pipeline failed')
      setJobData(data.job_data)
      if (data.flagged) {
        setActiveTab('pass1')
        setStep('done')
        setError(`Listing flagged for review: ${data.flag_reason}`)
        return
      }
      setReview(data.review)
      setCaption(data.caption)
      setActiveTab('pass3')
      setStep('done')
    } catch (e) {
      setError(e.message)
      setStep('idle')
    }
  }

  // ── Step-by-step controls ────────────────────────────────────────────────────
  const runPass1 = async () => {
    if (!topic.trim()) { setError('Topic is required'); return }
    setDraft(null); setReview(null); setCaption(null); setError('')
    setStep('pass1'); setActiveTab('pass1')
    try {
      const res = await fetch('/api/llm/generate-script', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pillar, topic, news_context: newsContext, additional_notes: notes }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed')
      setDraft(data); setStep('done')
    } catch (e) { setError(e.message); setStep('idle') }
  }

  const runPass2 = async () => {
    if (!draft) return
    setReview(null); setCaption(null); setError('')
    setStep('pass2'); setActiveTab('pass2')
    try {
      const res = await fetch('/api/llm/fact-check', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ script: draft.script, pillar }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed')
      setReview(data); setStep('done')
    } catch (e) { setError(e.message); setStep('done') }
  }

  const runPass3 = async () => {
    if (!review) return
    setCaption(null); setError('')
    setStep('pass3'); setActiveTab('pass3')
    try {
      const res = await fetch('/api/llm/generate-caption', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pillar,
          verified_script: review.verified_script,
          topic,
          recent_hashtags: [],
        }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed')
      setCaption(data); setStep('done')
    } catch (e) { setError(e.message); setStep('done') }
  }

  const tabBadge = (pass) => {
    const map = { pass1: draft, pass2: review, pass3: caption }
    if (!map[pass]) return null
    if (pass === 'pass2' && review) return review.verdict === 'VERIFIED' ? 'bg-emerald-400' : 'bg-red-400'
    return 'bg-emerald-400'
  }

  const stepIndex = STEPS.findIndex(s => s.key === step)

  return (
    <div className="max-w-6xl mx-auto space-y-5">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white">LLM Content Pipeline</h1>
        <p className="text-sm text-gray-400 mt-1">
          Three-pass pipeline — Pass 1: script draft → Pass 2: safety check → Pass 3: caption + hashtags
        </p>
      </div>

      {/* Progress indicator */}
      <div className="flex items-center gap-1.5 text-xs overflow-x-auto">
        {STEPS.map(({ key, label }, i) => (
          <div key={key} className="flex items-center gap-1.5 shrink-0">
            <span className={`px-2.5 py-1 rounded-full font-medium transition-colors ${
              step === key
                ? 'bg-emerald-600 text-white'
                : i < stepIndex
                  ? 'bg-emerald-900/50 text-emerald-500'
                  : 'bg-gray-700 text-gray-500'
            }`}>{label}</span>
            {i < STEPS.length - 1 && <span className="text-gray-700">→</span>}
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[300px_1fr] gap-6">
        {/* Input panel */}
        <div className="bg-gray-800 rounded-xl p-5 space-y-4 self-start">
          <p className="text-xs text-gray-400 uppercase tracking-wide font-medium">Input</p>

          <div>
            <label className="block text-xs text-gray-400 mb-1.5">Pillar</label>
            <select value={pillar} onChange={e => handlePillarChange(e.target.value)}
              className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                         focus:ring-2 focus:ring-emerald-500 outline-none">
              {PILLARS.map(p => (
                <option key={p.value} value={p.value}>{p.label} — {p.character}</option>
              ))}
            </select>
          </div>

          {/* Job mode — shown when JOB_ALERT is selected */}
          {pillar === 'JOB_ALERT' ? (
            <div className="space-y-3 border border-amber-700/30 bg-amber-900/10 rounded-xl p-3">
              <p className="text-xs text-amber-400 font-medium">Job Listing Mode — Ate Cita</p>
              <div>
                <label className="block text-xs text-gray-400 mb-1.5">
                  Source
                </label>
                <select value={jobSource} onChange={e => setJobSource(e.target.value)}
                  className="w-full bg-gray-700 text-white rounded-lg px-3 py-2 text-sm
                             focus:ring-2 focus:ring-amber-500 outline-none">
                  {JOB_SOURCES.map(s => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs text-gray-400 mb-1.5">
                  Raw Job Listing <span className="text-amber-400">*</span>
                </label>
                <textarea
                  value={rawListing}
                  onChange={e => setRawListing(e.target.value)}
                  rows={6}
                  placeholder="Paste the full raw job description here — qualifications, duties, how to apply…"
                  className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                             focus:ring-2 focus:ring-amber-500 outline-none
                             placeholder-gray-500 resize-none"
                />
              </div>
              <p className="text-xs text-gray-600">
                Or use the topic field below for a general JOB_ALERT script.
              </p>
            </div>
          ) : null}

          {/* Standard inputs — always shown for non-job, optional for JOB_ALERT */}
          {(!isJobMode) && (
            <>
              <div>
                <label className="block text-xs text-gray-400 mb-1.5">
                  Topic <span className="text-red-400">*</span>
                </label>
                <input type="text" value={topic} onChange={e => setTopic(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && !isLoading && runPipeline()}
                  placeholder="e.g. Palawan coral reef recovery"
                  className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                             focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500" />
              </div>

              <div>
                <label className="block text-xs text-gray-400 mb-1.5">News Context <span className="text-gray-600">(optional)</span></label>
                <textarea value={newsContext} onChange={e => setNewsContext(e.target.value)}
                  rows={3} placeholder="Paste news summary here…"
                  className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                             focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500 resize-none" />
              </div>

              <div>
                <label className="block text-xs text-gray-400 mb-1.5">Notes <span className="text-gray-600">(optional)</span></label>
                <textarea value={notes} onChange={e => setNotes(e.target.value)}
                  rows={2} placeholder="Specific angle…"
                  className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                             focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500 resize-none" />
              </div>
            </>
          )}

          {error && (
            <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{error}</p>
          )}

          {/* Primary: full pipeline */}
          <button onClick={runPipeline} disabled={isLoading}
            className={`w-full disabled:bg-gray-600 disabled:cursor-not-allowed
                       text-white font-semibold py-2.5 rounded-lg transition-colors text-sm
                       ${isJobMode
                         ? 'bg-amber-600 hover:bg-amber-500'
                         : 'bg-emerald-600 hover:bg-emerald-500'
                       }`}>
            {isLoading
              ? step === 'pass1' ? 'Processing…' : step === 'pass2' ? 'Checking…' : 'Captioning…'
              : isJobMode
                ? `Format Job + Pipeline`
                : `Full Pipeline — ${selectedPillar?.character}`}
          </button>

          {/* Step-by-step — only for standard (non-job) mode */}
          {!isJobMode && (
            <div className="space-y-1.5 pt-1">
              <p className="text-xs text-gray-600">Or step by step:</p>
              <button onClick={runPass1} disabled={isLoading}
                className="w-full bg-gray-700 hover:bg-gray-600 disabled:opacity-40
                           disabled:cursor-not-allowed text-gray-300 text-xs py-2 rounded-lg transition-colors">
                1 · Draft Script
              </button>
              <button onClick={runPass2} disabled={isLoading || !draft}
                className="w-full bg-gray-700 hover:bg-gray-600 disabled:opacity-40
                           disabled:cursor-not-allowed text-gray-300 text-xs py-2 rounded-lg transition-colors">
                2 · Safety Check
              </button>
              <button onClick={runPass3} disabled={isLoading || !review}
                className="w-full bg-gray-700 hover:bg-gray-600 disabled:opacity-40
                           disabled:cursor-not-allowed text-gray-300 text-xs py-2 rounded-lg transition-colors">
                3 · Generate Caption
              </button>
            </div>
          )}

          {(draft || review || caption) && (
            <button onClick={reset}
              className="w-full text-gray-600 hover:text-gray-400 text-xs py-1 transition-colors">
              Clear all
            </button>
          )}
        </div>

        {/* Tabbed output */}
        <div className="bg-gray-800 rounded-xl overflow-hidden">
          {/* Tab bar */}
          <div className="flex border-b border-gray-700 px-2 overflow-x-auto">
            <Tab id="pass1" label="Pass 1 — Script"       active={activeTab === 'pass1'} onClick={setActiveTab} badge={tabBadge('pass1')} />
            <Tab id="pass2" label="Pass 2 — Safety"       active={activeTab === 'pass2'} onClick={setActiveTab} badge={tabBadge('pass2')} />
            <Tab id="pass3" label="Pass 3 — Caption"      active={activeTab === 'pass3'} onClick={setActiveTab} badge={tabBadge('pass3')} />
          </div>

          {/* Tab content */}
          <div className="p-5 overflow-y-auto max-h-[calc(100vh-280px)]">
            {activeTab === 'pass1' && (
              <Pass1Panel draft={draft} jobData={jobData} loading={step === 'pass1'} />
            )}
            {activeTab === 'pass2' && (
              <Pass2Panel review={review} loading={step === 'pass2'} />
            )}
            {activeTab === 'pass3' && (
              <Pass3Panel caption={caption} loading={step === 'pass3'} />
            )}
          </div>
        </div>
      </div>

      {/* Collapsible raw JSON */}
      {(draft || jobData || review || caption) && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {[
            { label: jobData ? 'Job Formatter JSON' : 'Pass 1 JSON', data: jobData ?? draft },
            { label: 'Pass 2 JSON', data: review },
            { label: 'Pass 3 JSON', data: caption },
          ].filter(p => p.data).map(({ label, data }) => (
            <details key={label} className="bg-gray-800 rounded-xl p-3">
              <summary className="text-xs text-gray-500 uppercase tracking-wide cursor-pointer">{label}</summary>
              <pre className="mt-2 text-xs text-gray-400 overflow-auto max-h-40 bg-gray-900 rounded p-2 leading-relaxed">
                {JSON.stringify(data, null, 2)}
              </pre>
            </details>
          ))}
        </div>
      )}
    </div>
  )
}
