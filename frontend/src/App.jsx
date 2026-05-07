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
import VoiceChatbot from './components/VoiceChatbot'

const NAV = [
  { to: '/',           icon: '◉', label: 'Dashboard'     },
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

export default function App() {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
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

        <div className="px-4 py-3 border-t border-gray-700">
          <p className="text-xs text-gray-600">Puerto Princesa, Palawan</p>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        <div className="p-6">
          <Routes>
            <Route path="/"           element={<Dashboard />}    />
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

      {/* Persistent floating voice button */}
      <VoiceChatbot />
    </div>
  )
}
