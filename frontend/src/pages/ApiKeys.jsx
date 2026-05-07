import { useState, useEffect } from 'react'

const PROVIDERS = [
  { id: 'gemini',      label: 'Gemini (Google)',  note: 'Used for script generation, fact-checking, news scoring' },
  { id: 'openrouter',  label: 'OpenRouter',       note: 'Fallback LLM provider'           },
  { id: 'instagram',   label: 'Instagram Graph',  note: 'For auto-posting Reels'           },
  { id: 'buffer',      label: 'Buffer',           note: 'Scheduling and queue management'  },
]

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
    setBusy(true)
    await onDelete(provider)
    setBusy(false)
  }

  return (
    <div className="bg-gray-800 rounded-xl p-4">
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-2">
          <span className={`w-2 h-2 rounded-full ${configured ? 'bg-emerald-400' : 'bg-gray-600'}`} />
          <p className="font-medium text-sm text-white">{label}</p>
        </div>
        <div className="flex gap-2">
          {configured && !editing && (
            <button
              onClick={remove}
              disabled={busy}
              className="text-xs text-red-400 hover:text-red-300 disabled:opacity-50"
            >
              Remove
            </button>
          )}
          <button
            onClick={() => setEditing(!editing)}
            className="text-xs text-emerald-400 hover:text-emerald-300"
          >
            {editing ? 'Cancel' : configured ? 'Replace' : 'Add'}
          </button>
        </div>
      </div>
      <p className="text-xs text-gray-500 mb-2">{note}</p>

      {editing && (
        <div className="flex gap-2 mt-2">
          <input
            type="password"
            value={value}
            onChange={e => setValue(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && save()}
            placeholder="Paste API key…"
            className="flex-1 bg-gray-700 text-white rounded-lg px-3 py-2 text-sm
                       focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500"
          />
          <button
            onClick={save}
            disabled={busy || !value.trim()}
            className="bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                       text-white text-sm px-4 rounded-lg transition-colors"
          >
            Save
          </button>
        </div>
      )}
    </div>
  )
}

export default function ApiKeys() {
  const [status, setStatus] = useState({})
  const [flash, setFlash]   = useState('')

  const load = async () => {
    const res = await fetch('/api/keys/')
    if (res.ok) setStatus(await res.json())
  }

  useEffect(() => { load() }, [])

  const showFlash = msg => { setFlash(msg); setTimeout(() => setFlash(''), 2500) }

  const handleSave = async (provider, key) => {
    const res = await fetch('/api/keys/', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provider, key }),
    })
    if (res.ok) { showFlash(`${provider} key saved`); load() }
  }

  const handleDelete = async provider => {
    const res = await fetch(`/api/keys/${provider}`, { method: 'DELETE' })
    if (res.ok) { showFlash(`${provider} key removed`); load() }
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">API Keys</h1>
        <p className="text-sm text-gray-400 mt-1">
          Keys are encrypted with Fernet before being stored in the local database.
        </p>
      </div>

      {flash && (
        <div className="bg-emerald-900/30 border border-emerald-700 text-emerald-300
                        text-sm rounded-lg px-4 py-2">
          {flash}
        </div>
      )}

      <div className="space-y-3">
        {PROVIDERS.map(p => (
          <KeyRow
            key={p.id}
            {...p}
            configured={status[p.id]?.configured ?? false}
            onSave={handleSave}
            onDelete={handleDelete}
          />
        ))}
      </div>

      <p className="text-xs text-gray-600">
        LLM fallback order: Ollama (local) → Gemini → OpenRouter
      </p>
    </div>
  )
}
