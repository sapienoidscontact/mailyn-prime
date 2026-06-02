import { useState } from 'react'
import { Routes, Route, NavLink } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import NicheManager from './pages/NicheManager'
import ApiKeys from './pages/ApiKeys'
import LLMManager from './pages/LLMManager'
import ImageStudio from './pages/ImageStudio'
import VideoStudio from './pages/VideoStudio'
import VoiceStudio from './pages/VoiceStudio'
import NewsEngine from './pages/NewsEngine'
import SocialManager from './pages/SocialManager'
import Automation from './pages/Automation'
import AccountsPage from './pages/AccountsPage'
import VoiceChatbot from './components/VoiceChatbot'
import SmartWorkspace from './components/SmartWorkspace'
import { AccountProvider, useAccount } from './contexts/AccountContext'

const NAV = [
  { to: '/',           icon: '◉', label: 'Dashboard'     },
  { to: '/accounts',   icon: '⊕', label: 'Accounts'      },
  { to: '/niche',      icon: '◎', label: 'Niche'         },
  { to: '/keys',       icon: '⚿', label: 'API Keys'      },
  { to: '/llm',        icon: '⬡', label: 'LLM Manager'   },
  { to: '/image',      icon: '⬛', label: 'Image Studio'  },
  { to: '/video',      icon: '▶', label: 'Video Studio'  },
  { to: '/voice',      icon: '♪', label: 'Voice Studio'  },
  { to: '/news',       icon: '◈', label: 'News Engine'   },
  { to: '/social',     icon: '⟳', label: 'Social'        },
  { to: '/automation', icon: '⚙', label: 'Automation'    },
]

// ── Sidebar account switcher ───────────────────────────────────────────────────

function AccountSwitcher() {
  const { accounts, active, switchTo } = useAccount()
  const [open, setOpen] = useState(false)

  if (!active) return null

  return (
    <div className="relative px-3 pb-2">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center gap-2 px-3 py-2 rounded-lg bg-gray-700/60
                   hover:bg-gray-700 border border-gray-600/40 transition-colors text-left"
      >
        <div className="w-2 h-2 rounded-full bg-emerald-400 flex-shrink-0" />
        <div className="flex-1 min-w-0">
          <p className="text-xs font-semibold text-white truncate">{active.name}</p>
          <p className="text-[10px] text-gray-500 truncate">
            {active.language === 'tl' ? 'Taglish' : active.language?.toUpperCase()} · active
          </p>
        </div>
        <span className="text-gray-500 text-[10px]">{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <div className="absolute left-3 right-3 bottom-full mb-1 bg-gray-900 border border-gray-700
                        rounded-xl shadow-2xl overflow-hidden z-50">
          <p className="text-[10px] text-gray-600 uppercase tracking-wider px-3 pt-2 pb-1">
            Switch Account
          </p>
          {accounts.map(a => (
            <button
              key={a.id}
              onClick={() => { switchTo(a.id); setOpen(false) }}
              className={`w-full text-left px-3 py-2.5 flex items-center gap-2 transition-colors
                ${a.id === active.id
                  ? 'bg-emerald-900/30 text-emerald-300'
                  : 'text-gray-300 hover:bg-gray-800'}`}
            >
              <div className={`w-1.5 h-1.5 rounded-full flex-shrink-0
                ${a.is_active ? 'bg-emerald-400' : 'bg-gray-600'}`} />
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium truncate">{a.name}</p>
                <p className="text-[10px] text-gray-600 truncate">
                  {a.language === 'tl' ? 'Taglish' : a.language?.toUpperCase()} · {a.slug}
                </p>
              </div>
              {a.id === active.id && <span className="text-emerald-500 text-[10px]">✓</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Layout ────────────────────────────────────────────────────────────────────

function Layout() {
  return (
    <div className="flex h-screen overflow-hidden">
      <aside className="w-52 bg-gray-800 flex flex-col shrink-0 border-r border-gray-700">
        <div className="px-3 py-4 border-b border-gray-700 flex items-center justify-center">
          <img src="/logo.png" alt="Palawan Creator" className="w-full object-contain h-10" />
        </div>

        <nav className="flex-1 overflow-y-auto py-2">
          {NAV.map(({ to, icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-4 py-2.5 text-sm transition-colors ${
                  isActive
                    ? 'bg-emerald-600/20 text-emerald-400 border-r-2 border-emerald-400'
                    : 'text-gray-400 hover:text-white hover:bg-gray-700/50'
                }`
              }
            >
              <span className="text-base w-4 text-center">{icon}</span>
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-gray-700/60 pt-2">
          <AccountSwitcher />
          <p className="text-[10px] text-gray-700 text-center pb-2">Puerto Princesa, Palawan</p>
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto flex flex-col">
        <SmartWorkspace />
        <div className="p-6 flex-1">
          <Routes>
            <Route path="/"           element={<Dashboard />}    />
            <Route path="/accounts"   element={<AccountsPage />} />
            <Route path="/niche"      element={<NicheManager />} />
            <Route path="/keys"       element={<ApiKeys />}      />
            <Route path="/llm"        element={<LLMManager />}   />
            <Route path="/image"      element={<ImageStudio />}  />
            <Route path="/video"      element={<VideoStudio />}  />
            <Route path="/voice"      element={<VoiceStudio />}  />
            <Route path="/news"       element={<NewsEngine />}   />
            <Route path="/social"     element={<SocialManager />}/>
            <Route path="/automation" element={<Automation />}   />
          </Routes>
        </div>
      </main>

      <VoiceChatbot />
    </div>
  )
}

export default function App() {
  return (
    <AccountProvider>
      <Layout />
    </AccountProvider>
  )
}
