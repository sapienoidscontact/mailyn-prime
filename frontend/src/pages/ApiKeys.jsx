import { useState, useEffect } from 'react'

function KeyRow({ provider, label, note, configured, onSave, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [value, setValue]     = useState('')
  const [busy, setBusy]       = useState(false)

  const save = async () => {
    if (!value.trim()) return
    setBusy(true)
    await onSave(provider, value.trim())
    setValue('')
    setEditing(false)
    setBusy(false)
  }

  const remove = async () => {
    if (!window.confirm(`Remove ${label}?`)) return
    setBusy(true)
    await onDelete(provider)
    setBusy(false)
  }

  return (
    <div className="bg-gray-900/60 rounded-lg p-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className={`w-2 h-2 rounded-full shrink-0 ${configured ? 'bg-emerald-400' : 'bg-gray-600'}`} />
          <div>
            <p className="text-sm text-white font-medium">{label}</p>
            {note && <p className="text-xs text-gray-500">{note}</p>}
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {configured && !editing && (
            <button onClick={remove} disabled={busy}
              className="text-xs text-red-400 hover:text-red-300 disabled:opacity-50">
              Remove
            </button>
          )}
          <button onClick={() => setEditing(!editing)}
            className="text-xs text-emerald-400 hover:text-emerald-300">
            {editing ? 'Cancel' : configured ? 'Replace' : 'Add'}
          </button>
        </div>
      </div>

      {editing && (
        <div className="flex gap-2 mt-2">
          <input
            type="password"
            value={value}
            onChange={e => setValue(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && save()}
            placeholder="Paste key here…"
            className="flex-1 bg-gray-700 text-white rounded-lg px-3 py-1.5 text-sm
                       focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500"
          />
          <button onClick={save} disabled={busy || !value.trim()}
            className="bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                       text-white text-xs px-3 rounded-lg transition-colors">
            Save
          </button>
        </div>
      )}
    </div>
  )
}


function Section({ title, badge, children, note }) {
  return (
    <div className="bg-gray-800 rounded-xl p-5 space-y-3">
      <div className="flex items-center gap-2">
        <h2 className="text-sm font-semibold text-gray-200 uppercase tracking-wide">{title}</h2>
        {badge && (
          <span className="text-xs bg-gray-700 text-gray-400 px-2 py-0.5 rounded-full">{badge}</span>
        )}
      </div>
      {note && <p className="text-xs text-gray-500">{note}</p>}
      <div className="space-y-2">{children}</div>
    </div>
  )
}


function InstagramAccount({ number, providerToken, providerUserId, status, active, onSave, onDelete, onSwitch, busy }) {
  const isActive = active === String(number)

  return (
    <div className={`rounded-xl border p-4 space-y-3 transition-colors ${
      isActive ? 'border-emerald-600/50 bg-emerald-950/20' : 'border-gray-700 bg-gray-900/40'
    }`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <p className="text-sm font-semibold text-white">Account {number}</p>
          {isActive && (
            <span className="text-xs bg-emerald-600 text-white px-2 py-0.5 rounded-full">Active</span>
          )}
        </div>
        {!isActive && (
          <button onClick={() => onSwitch(String(number))} disabled={busy}
            className="text-xs bg-gray-700 hover:bg-gray-600 text-gray-300
                       px-3 py-1 rounded-lg transition-colors disabled:opacity-50">
            Set as Active
          </button>
        )}
      </div>

      <KeyRow
        provider={providerToken}
        label="Access Token"
        note="From Meta Developer — long-lived page access token"
        configured={status[providerToken]?.configured ?? false}
        onSave={onSave}
        onDelete={onDelete}
      />
      <KeyRow
        provider={providerUserId}
        label="Instagram User ID"
        note="Numeric ID (not username) — find it in Meta Business Suite"
        configured={status[providerUserId]?.configured ?? false}
        onSave={onSave}
        onDelete={onDelete}
      />
    </div>
  )
}


export default function ApiKeys() {
  const [status,        setStatus]        = useState({})
  const [activeAccount, setActiveAccount] = useState('1')
  const [flash,         setFlash]         = useState('')
  const [switchBusy,    setSwitchBusy]    = useState(false)

  const load = async () => {
    const [keysRes, acctRes] = await Promise.all([
      fetch('/api/keys/').then(r => r.json()),
      fetch('/api/keys/active-account').then(r => r.json()),
    ])
    setStatus(keysRes)
    setActiveAccount(acctRes.account || '1')
  }

  useEffect(() => { load() }, [])

  const showFlash = msg => {
    setFlash(msg)
    setTimeout(() => setFlash(''), 2500)
  }

  const handleSave = async (provider, key) => {
    const res = await fetch('/api/keys/', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provider, key }),
    })
    if (res.ok) { showFlash(`Saved`); load() }
    else showFlash('Save failed')
  }

  const handleDelete = async provider => {
    const res = await fetch(`/api/keys/${provider}`, { method: 'DELETE' })
    if (res.ok) { showFlash('Removed'); load() }
  }

  const handleSwitch = async account => {
    setSwitchBusy(true)
    const res = await fetch('/api/keys/active-account', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account }),
    })
    if (res.ok) {
      setActiveAccount(account)
      showFlash(`Switched to Account ${account}`)
    }
    setSwitchBusy(false)
  }

  return (
    <div className="max-w-2xl mx-auto space-y-5">

      <div>
        <h1 className="text-2xl font-bold text-white">API Keys & Accounts</h1>
        <p className="text-sm text-gray-400 mt-1">
          All keys are Fernet-encrypted before being stored in the local database.
        </p>
      </div>

      {flash && (
        <div className="bg-emerald-900/30 border border-emerald-700 text-emerald-300
                        text-sm rounded-lg px-4 py-2">
          {flash}
        </div>
      )}

      {/* ── LLM chain status banner ────────────────────────────── */}
      <div className="bg-gray-800 rounded-xl px-4 py-3">
        <p className="text-xs text-gray-400 mb-2 font-semibold uppercase tracking-wide">AI Fallback Chain</p>
        <div className="flex flex-wrap gap-2 items-center text-xs">
          {[
            { label: 'Gemini',       ok: status.gemini?.configured || status.gemini_2?.configured },
            { label: 'Groq',         ok: status.groq?.configured },
            { label: 'OpenRouter',   ok: status.openrouter?.configured },
            { label: 'Pollinations', ok: true, free: true },
          ].map((p, i, arr) => (
            <span key={p.label} className="flex items-center gap-1.5">
              <span className={`px-2 py-0.5 rounded-full font-medium ${
                p.free ? 'bg-blue-900/50 text-blue-300 border border-blue-700/50' :
                p.ok   ? 'bg-emerald-900/50 text-emerald-300 border border-emerald-700/50' :
                         'bg-gray-700 text-gray-500'
              }`}>
                {p.label}{p.free ? ' (free)' : ''}
              </span>
              {i < arr.length - 1 && <span className="text-gray-600">→</span>}
            </span>
          ))}
        </div>
        <p className="text-xs text-gray-600 mt-2">
          Pollinations is always active with no key — the app will always have a working AI.
        </p>
      </div>

      {/* ── Gemini ─────────────────────────────────────────────── */}
      <Section
        title="Gemini API Keys"
        note="Fastest and most capable. Primary key used first — backup auto-activates on quota errors. Free at aistudio.google.com/apikey"
      >
        <KeyRow
          provider="gemini"
          label="Primary Key"
          note="Main key — used for all LLM calls"
          configured={status.gemini?.configured ?? false}
          onSave={handleSave}
          onDelete={handleDelete}
        />
        <KeyRow
          provider="gemini_2"
          label="Backup Key"
          note="Auto-failover when primary hits quota (429)"
          configured={status.gemini_2?.configured ?? false}
          onSave={handleSave}
          onDelete={handleDelete}
        />
      </Section>

      {/* ── Groq ───────────────────────────────────────────────── */}
      <Section
        title="Groq"
        badge="Free tier"
        note="Very fast. Free account at console.groq.com — no credit card needed. 14,400 requests/day."
      >
        <KeyRow
          provider="groq"
          label="Groq API Key"
          note="Free at console.groq.com → API Keys → Create API Key"
          configured={status.groq?.configured ?? false}
          onSave={handleSave}
          onDelete={handleDelete}
        />
      </Section>

      {/* ── Instagram Accounts ─────────────────────────────────── */}
      <Section
        title="Instagram Accounts"
        note="Add up to 2 accounts. Switch the active one at any time — all automation posts go to the active account."
      >
        <InstagramAccount
          number={1}
          providerToken="instagram"
          providerUserId="ig_user_id"
          status={status}
          active={activeAccount}
          onSave={handleSave}
          onDelete={handleDelete}
          onSwitch={handleSwitch}
          busy={switchBusy}
        />
        <InstagramAccount
          number={2}
          providerToken="instagram_2"
          providerUserId="ig_user_id_2"
          status={status}
          active={activeAccount}
          onSave={handleSave}
          onDelete={handleDelete}
          onSwitch={handleSwitch}
          busy={switchBusy}
        />
      </Section>

      {/* ── Other ──────────────────────────────────────────────── */}
      <Section title="Other Keys">
        <KeyRow
          provider="pexels"
          label="Pexels"
          note="Free stock video clips for Reels — get key at pexels.com/api"
          configured={status.pexels?.configured ?? false}
          onSave={handleSave}
          onDelete={handleDelete}
        />
        <KeyRow
          provider="openrouter"
          label="OpenRouter"
          note="Access to 100+ models. Free models available at openrouter.ai"
          configured={status.openrouter?.configured ?? false}
          onSave={handleSave}
          onDelete={handleDelete}
        />
      </Section>

      <p className="text-xs text-gray-600">
        LLM order: Gemini → Groq → OpenRouter → Pollinations (always free, no key)
      </p>
    </div>
  )
}
