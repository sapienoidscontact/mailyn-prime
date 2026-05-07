import { useState } from 'react'

export default function PasswordModal({ title = 'Enter Password', onConfirm, onCancel }) {
  const [value, setValue] = useState('')
  const [error, setError] = useState('')

  const submit = () => {
    if (!value.trim()) { setError('Password required'); return }
    onConfirm(value)
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
      <div className="bg-gray-800 rounded-xl p-6 w-80 space-y-4 shadow-2xl border border-gray-700">
        <h2 className="text-white font-semibold">{title}</h2>
        <input
          type="password"
          value={value}
          onChange={e => { setValue(e.target.value); setError('') }}
          onKeyDown={e => e.key === 'Enter' && submit()}
          autoFocus
          placeholder="Password"
          className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-sm
                     focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500"
        />
        {error && <p className="text-red-400 text-xs">{error}</p>}
        <div className="flex gap-3">
          <button onClick={onCancel}
            className="flex-1 bg-gray-700 hover:bg-gray-600 text-white text-sm py-2 rounded-lg transition-colors">
            Cancel
          </button>
          <button onClick={submit}
            className="flex-1 bg-emerald-600 hover:bg-emerald-500 text-white text-sm py-2 rounded-lg transition-colors">
            Confirm
          </button>
        </div>
      </div>
    </div>
  )
}
