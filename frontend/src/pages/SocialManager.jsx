import { useState, useEffect } from 'react'

function StatusBadge({ valid }) {
  return valid
    ? <span className="text-xs bg-emerald-900/40 text-emerald-400 border border-emerald-700/50 px-2 py-0.5 rounded-full">Connected</span>
    : <span className="text-xs bg-red-900/30 text-red-400 border border-red-700/40 px-2 py-0.5 rounded-full">Not connected</span>
}

export default function SocialManager() {
  const [status,        setStatus]        = useState(null)
  const [checking,      setChecking]      = useState(true)
  const [appId,         setAppId]         = useState('')
  const [appSecret,     setAppSecret]     = useState('')
  const [savingApp,     setSavingApp]     = useState(false)
  const [appSaved,      setAppSaved]      = useState(false)
  const [appConfigured, setAppConfigured] = useState(false)

  // Paste-token flow
  const [shortToken,    setShortToken]    = useState('')
  const [exchanging,    setExchanging]    = useState(false)
  const [exchangeResult, setExchangeResult] = useState(null)
  const [exchangeError,  setExchangeError]  = useState('')

  const checkStatus = async () => {
    setChecking(true)
    try {
      const [tokenRes, keysRes] = await Promise.all([
        fetch('/api/social/verify-token'),
        fetch('/api/keys/'),
      ])
      setStatus(await tokenRes.json())
      const keys = await keysRes.json()
      setAppConfigured(keys.fb_app_id?.configured && keys.fb_app_secret?.configured)
    } catch (e) {
      setStatus({ valid: false, reason: e.message })
    } finally {
      setChecking(false)
    }
  }

  useEffect(() => { checkStatus() }, [])

  const saveAppCredentials = async () => {
    if (!appId.trim() || !appSecret.trim()) return
    setSavingApp(true); setAppSaved(false)
    try {
      await Promise.all([
        fetch('/api/keys/', { method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ provider: 'fb_app_id', key: appId.trim() }) }),
        fetch('/api/keys/', { method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ provider: 'fb_app_secret', key: appSecret.trim() }) }),
      ])
      setAppSaved(true); setAppConfigured(true)
      setAppId(''); setAppSecret('')
    } finally {
      setSavingApp(false)
    }
  }

  const exchangeToken = async () => {
    if (!shortToken.trim()) return
    setExchanging(true); setExchangeError(''); setExchangeResult(null)
    try {
      const res  = await fetch('/api/social/auth/exchange-token', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ short_lived_token: shortToken.trim() }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Exchange failed')
      setExchangeResult(data)
      setShortToken('')
      await checkStatus()
    } catch (e) {
      setExchangeError(e.message)
    } finally {
      setExchanging(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Social Manager</h1>
        <p className="text-sm text-gray-400 mt-1">Connect your Instagram Business account to enable auto-posting.</p>
      </div>

      {/* Connection status */}
      <div className="bg-gray-800 rounded-xl p-5 space-y-3">
        <div className="flex items-center justify-between">
          <p className="text-sm font-medium text-gray-300">Instagram Account</p>
          {checking
            ? <span className="text-xs text-gray-500">Checking…</span>
            : <StatusBadge valid={status?.valid} />}
        </div>

        {status?.valid ? (
          <div className="bg-gray-700/50 rounded-lg px-4 py-3 space-y-1">
            <div className="flex items-center gap-2">
              <span className="text-white font-semibold">@{status.username}</span>
              {status.account_type && (
                <span className="text-xs bg-blue-900/40 text-blue-400 px-2 py-0.5 rounded-full">
                  {status.account_type}
                </span>
              )}
            </div>
            {status.followers_count !== undefined && (
              <p className="text-xs text-gray-400">{status.followers_count?.toLocaleString()} followers</p>
            )}
            {status.expires_in_days !== undefined && status.expires_in_days < 9999 && (
              <p className={`text-xs ${status.expires_in_days < 7 ? 'text-red-400' : 'text-gray-500'}`}>
                Token expires in {status.expires_in_days} days — reconnect before expiry
              </p>
            )}
          </div>
        ) : (
          !checking && (
            <p className="text-xs text-gray-500">{status?.reason || 'No Instagram account connected.'}</p>
          )
        )}

        <button onClick={checkStatus} disabled={checking}
          className="text-xs bg-gray-700 hover:bg-gray-600 disabled:opacity-40
                     text-gray-300 px-3 py-1.5 rounded-lg transition-colors">
          Refresh status
        </button>
      </div>

      {/* ── EASIEST METHOD: paste token from Graph API Explorer ─────────────── */}
      <div className="bg-gray-800 rounded-xl p-5 space-y-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <p className="text-sm font-medium text-gray-300">Connect via Graph API Explorer</p>
            <span className="text-xs bg-emerald-900/40 text-emerald-400 px-2 py-0.5 rounded-full">Easiest</span>
          </div>
          <p className="text-xs text-gray-500 leading-relaxed">
            Generate a token at Graph API Explorer, paste it here. The app exchanges it
            for a long-lived 60-day token and saves it automatically.
          </p>
        </div>

        {/* Steps */}
        <div className="bg-gray-900/50 rounded-lg p-4 space-y-2 text-xs text-gray-400">
          {[
            ['1', 'Open', 'developers.facebook.com/tools/explorer', 'https://developers.facebook.com/tools/explorer'],
            ['2', 'Select your App from the dropdown (top right)'],
            ['3', 'Click "Add a Permission" → add:', 'instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement, business_management'],
            ['4', 'Click "Generate Access Token" → log in → Allow'],
            ['5', 'Copy the token → paste below'],
          ].map(([n, ...parts]) => (
            <div key={n} className="flex gap-2.5 items-start">
              <span className="flex-shrink-0 w-4 h-4 bg-emerald-800/60 text-emerald-300 rounded-full
                               flex items-center justify-center font-semibold text-[10px] mt-0.5">{n}</span>
              <span className="leading-relaxed">
                {parts[0]}
                {parts[1] && parts[2] && (
                  <a href={parts[2]} target="_blank" rel="noreferrer"
                    className="ml-1 text-emerald-400 underline underline-offset-2">
                    {parts[1]}
                  </a>
                )}
                {parts[1] && !parts[2] && (
                  <code className="ml-1 text-emerald-400 bg-gray-900/70 px-1 py-0.5 rounded font-mono text-[10px] break-all">
                    {parts[1]}
                  </code>
                )}
              </span>
            </div>
          ))}
        </div>

        <div>
          <label className="block text-xs text-gray-500 mb-1.5">Paste Token Here</label>
          <textarea value={shortToken} onChange={e => setShortToken(e.target.value)} rows={3}
            className="w-full bg-gray-700 text-white rounded-lg px-3 py-2.5 text-xs font-mono
                       focus:ring-2 focus:ring-emerald-500 outline-none resize-none break-all"
            placeholder="EAAGm0PX4ZCpsBA..." />
        </div>

        {exchangeError && (
          <p className="text-red-400 text-xs bg-red-900/20 rounded-lg px-3 py-2">{exchangeError}</p>
        )}

        {exchangeResult?.success && (
          <div className="text-xs text-emerald-400 bg-emerald-900/20 rounded-lg px-3 py-2 space-y-0.5">
            <p className="font-semibold">✓ Connected as @{exchangeResult.username}</p>
            <p className="text-emerald-600">Token: {exchangeResult.token_type}</p>
          </div>
        )}

        <button onClick={exchangeToken}
          disabled={exchanging || !shortToken.trim() || !appConfigured}
          className="w-full bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-600
                     disabled:cursor-not-allowed text-white font-semibold py-2.5
                     rounded-xl transition-colors text-sm">
          {exchanging ? 'Exchanging token…' : 'Save & Connect'}
        </button>

        {!appConfigured && (
          <p className="text-xs text-amber-400/70 text-center">
            Save App ID + App Secret below first (needed to exchange for long-lived token)
          </p>
        )}
      </div>

      {/* App credentials */}
      <div className="bg-gray-800 rounded-xl p-5 space-y-4">
        <div>
          <p className="text-sm font-medium text-gray-300">Facebook App Credentials</p>
          <p className="text-xs text-gray-500 mt-1">
            From <span className="text-emerald-500">developers.facebook.com</span> → Your App → Settings → Basic
          </p>
        </div>

        {appConfigured && !appId && (
          <div className="text-xs text-emerald-400 bg-emerald-900/20 rounded-lg px-3 py-2">
            ✓ App credentials saved. Enter new values to update.
          </div>
        )}

        <div className="space-y-3">
          <div>
            <label className="block text-xs text-gray-500 mb-1.5">App ID</label>
            <input value={appId} onChange={e => setAppId(e.target.value)}
              className="w-full bg-gray-700 text-white rounded-lg px-3 py-2 text-sm font-mono
                         focus:ring-2 focus:ring-emerald-500 outline-none"
              placeholder="123456789012345" />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1.5">App Secret</label>
            <input type="password" value={appSecret} onChange={e => setAppSecret(e.target.value)}
              className="w-full bg-gray-700 text-white rounded-lg px-3 py-2 text-sm font-mono
                         focus:ring-2 focus:ring-emerald-500 outline-none"
              placeholder="••••••••••••••••••••••••••••••••" />
          </div>
        </div>

        {appSaved && <p className="text-xs text-emerald-400">✓ Saved.</p>}

        <button onClick={saveAppCredentials}
          disabled={savingApp || !appId.trim() || !appSecret.trim()}
          className="w-full bg-gray-700 hover:bg-gray-600 disabled:bg-gray-700/50
                     disabled:cursor-not-allowed text-white font-semibold py-2.5
                     rounded-lg transition-colors text-sm">
          {savingApp ? 'Saving…' : 'Save App Credentials'}
        </button>
      </div>
    </div>
  )
}
