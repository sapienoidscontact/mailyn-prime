import { createContext, useContext, useEffect, useState } from 'react'

const AccountContext = createContext(null)

export function AccountProvider({ children }) {
  const [accounts,      setAccounts]      = useState([])
  const [activeId,      setActiveId]      = useState(() => {
    const stored = localStorage.getItem('activeAccountId')
    return stored ? parseInt(stored, 10) : 1
  })
  const [loading, setLoading] = useState(true)

  async function loadAccounts() {
    try {
      const r = await fetch('http://localhost:8765/api/accounts')
      const d = await r.json()
      const list = d.accounts || []
      setAccounts(list)
      // If stored activeId no longer exists, fall back to first account
      if (list.length && !list.find(a => a.id === activeId)) {
        switchTo(list[0].id)
      }
    } catch (_) {}
    setLoading(false)
  }

  function switchTo(id) {
    setActiveId(id)
    localStorage.setItem('activeAccountId', String(id))
  }

  useEffect(() => { loadAccounts() }, [])

  const active = accounts.find(a => a.id === activeId) || accounts[0] || null

  return (
    <AccountContext.Provider value={{ accounts, active, activeId, switchTo, reload: loadAccounts, loading }}>
      {children}
    </AccountContext.Provider>
  )
}

export function useAccount() {
  return useContext(AccountContext)
}
