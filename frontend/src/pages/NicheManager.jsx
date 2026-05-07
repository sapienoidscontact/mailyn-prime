import { useState, useEffect } from 'react'
import NicheLockBadge from '../components/NicheLockBadge'
import PasswordModal from '../components/PasswordModal'

export default function NicheManager() {
  const [niche, setNiche]     = useState('')
  const [desc, setDesc]       = useState('')
  const [current, setCurrent] = useState('')
  const [modal, setModal]     = useState(false)
  const [flash, setFlash]     = useState('')

  useEffect(() => {
    fetch('/api/niche/').then(r => r.json()).then(d => setCurrent(d.niche))
  }, [])

  const showFlash = msg => { setFlash(msg); setTimeout(() => setFlash(''), 2500) }

  const handleSave = async (password) => {
    setModal(false)
    const res = await fetch('/api/niche/', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-Niche-Password': password },
      body: JSON.stringify({ name: niche, description: desc }),
    })
    if (res.ok) { setCurrent(niche); showFlash('Niche updated') }
    else showFlash('Wrong password')
  }

  return (
    <div className="max-w-xl mx-auto space-y-6">
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-bold text-white">Niche Manager</h1>
        <NicheLockBadge locked />
      </div>

      <div className="bg-gray-800 rounded-xl p-5 space-y-1">
        <p className="text-xs text-gray-400">Current Active Niche</p>
        <p className="text-white font-medium">{current || '—'}</p>
      </div>

      <div className="bg-gray-800 rounded-xl p-5 space-y-4">
        <div>
          <label className="block text-xs text-gray-400 mb-1.5">New Niche Name</label>
          <input type="text" value={niche} onChange={e => setNiche(e.target.value)}
            placeholder="e.g. Palawan eco-tourism"
            className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                       focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500" />
        </div>
        <div>
          <label className="block text-xs text-gray-400 mb-1.5">Description</label>
          <textarea value={desc} onChange={e => setDesc(e.target.value)} rows={3}
            className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                       focus:ring-2 focus:ring-emerald-500 outline-none resize-none" />
        </div>
        {flash && <p className="text-emerald-400 text-sm">{flash}</p>}
        <button onClick={() => setModal(true)}
          className="w-full bg-emerald-600 hover:bg-emerald-500 text-white text-sm
                     font-semibold py-2.5 rounded-lg transition-colors">
          Update Niche (requires password)
        </button>
      </div>

      {modal && <PasswordModal title="Niche Lock Password" onConfirm={handleSave} onCancel={() => setModal(false)} />}
    </div>
  )
}
