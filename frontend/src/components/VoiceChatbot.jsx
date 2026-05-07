import { useState, useEffect, useRef, useCallback } from 'react'

const WS_URL = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/voice`

const INTENT_COLORS = {
  QUERY:   'text-blue-400',
  TRIGGER: 'text-emerald-400',
  CONTROL: 'text-yellow-400',
  GENERATE:'text-purple-400',
  STATUS:  'text-cyan-400',
}

// ── Speech Recognition setup ──────────────────────────────────────────────────
const SR = window.SpeechRecognition || window.webkitSpeechRecognition
const speechSupported = !!SR

// ── Audio playback queue ──────────────────────────────────────────────────────
class AudioQueue {
  constructor() { this._queue = []; this._playing = false }
  push(blob) { this._queue.push(blob); if (!this._playing) this._next() }
  _next() {
    if (!this._queue.length) { this._playing = false; return }
    this._playing = true
    const blob = this._queue.shift()
    const url  = URL.createObjectURL(blob)
    const audio = new Audio(url)
    audio.onended = () => { URL.revokeObjectURL(url); this._next() }
    audio.onerror = () => { URL.revokeObjectURL(url); this._next() }
    audio.play().catch(() => this._next())
  }
}

const audioQueue = new AudioQueue()

// ── Message bubble ────────────────────────────────────────────────────────────
function Bubble({ msg }) {
  const isUser = msg.role === 'user'
  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-3`}>
      <div className={`max-w-[85%] space-y-1 ${isUser ? 'items-end' : 'items-start'} flex flex-col`}>
        <div className={`rounded-2xl px-3 py-2 text-sm leading-relaxed
          ${isUser
            ? 'bg-emerald-700 text-white rounded-br-sm'
            : 'bg-gray-700 text-gray-200 rounded-bl-sm'
          }`}>
          {msg.text}
        </div>

        {/* Intent badge */}
        {msg.intent && (
          <div className="flex items-center gap-1.5 px-1">
            <span className={`text-xs font-mono ${INTENT_COLORS[msg.intent] ?? 'text-gray-500'}`}>
              {msg.intent}
            </span>
            {msg.action && (
              <span className="text-xs text-gray-600">· {msg.action}</span>
            )}
            {msg.confidence != null && (
              <span className="text-xs text-gray-600">
                · {Math.round(msg.confidence * 100)}%
              </span>
            )}
          </div>
        )}

        {/* Action result */}
        {msg.actionResult && (
          <div className="text-xs text-gray-500 bg-gray-800 rounded-lg px-2 py-1 max-w-full">
            {msg.actionResult.message ?? JSON.stringify(msg.actionResult).slice(0, 80)}
          </div>
        )}

        <span className="text-xs text-gray-600 px-1">{msg.time}</span>
      </div>
    </div>
  )
}

// ── Main component ────────────────────────────────────────────────────────────
export default function VoiceChatbot() {
  const [open, setOpen]         = useState(false)
  const [listening, setListening] = useState(false)
  const [wsStatus, setWsStatus] = useState('disconnected') // disconnected | connecting | connected | error
  const [messages, setMessages] = useState([])
  const [textInput, setTextInput] = useState('')

  const ws        = useRef(null)
  const sr        = useRef(null)
  const bottomRef = useRef(null)
  const pingTimer = useRef(null)

  const now = () => new Date().toLocaleTimeString('en-PH', { hour: '2-digit', minute: '2-digit' })

  const addMsg = useCallback((msg) => {
    setMessages(prev => [...prev.slice(-99), { id: Date.now() + Math.random(), time: now(), ...msg }])
  }, [])

  // ── WebSocket ───────────────────────────────────────────────────────────────
  const connectWS = useCallback(() => {
    if (ws.current?.readyState === WebSocket.OPEN) return
    setWsStatus('connecting')
    const socket = new WebSocket(WS_URL)
    socket.binaryType = 'blob'

    socket.onopen = () => {
      setWsStatus('connected')
      // keepalive ping every 25 s
      pingTimer.current = setInterval(() => {
        if (socket.readyState === WebSocket.OPEN)
          socket.send(JSON.stringify({ type: 'ping' }))
      }, 25000)
    }

    socket.onclose = () => {
      setWsStatus('disconnected')
      clearInterval(pingTimer.current)
    }

    socket.onerror = () => setWsStatus('error')

    socket.onmessage = (event) => {
      // Binary → audio
      if (event.data instanceof Blob) {
        audioQueue.push(event.data)
        return
      }
      // JSON message
      try {
        const msg = JSON.parse(event.data)
        if (msg.type === 'intent') {
          const d = msg.data
          setMessages(prev => {
            const updated = [...prev]
            // annotate the last user bubble with intent data
            for (let i = updated.length - 1; i >= 0; i--) {
              if (updated[i].role === 'user' && !updated[i].intent) {
                updated[i] = {
                  ...updated[i],
                  intent: d.intent,
                  action: d.action,
                  confidence: d.confidence,
                }
                break
              }
            }
            return updated
          })
          // If clarification needed, show the question as system message
          if (d.clarification_needed && d.clarification_question) {
            addMsg({ role: 'system', text: d.clarification_question })
          }
        } else if (msg.type === 'action_result') {
          const d = msg.data
          setMessages(prev => {
            const updated = [...prev]
            for (let i = updated.length - 1; i >= 0; i--) {
              if (updated[i].role === 'user') {
                updated[i] = { ...updated[i], actionResult: d }
                break
              }
            }
            return updated
          })
        }
      } catch (_) {}
    }

    ws.current = socket
  }, [addMsg])

  // Connect when panel opens, disconnect when it closes
  useEffect(() => {
    if (open) {
      connectWS()
    } else {
      clearInterval(pingTimer.current)
      ws.current?.close()
    }
    return () => {
      clearInterval(pingTimer.current)
    }
  }, [open, connectWS])

  // Auto-scroll to bottom
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // ── Send transcript ─────────────────────────────────────────────────────────
  const sendTranscript = useCallback((text) => {
    if (!text.trim()) return
    addMsg({ role: 'user', text })
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify({ type: 'transcript', text }))
    } else {
      addMsg({ role: 'system', text: 'Hindi nakakonekta. Subukan mo ulit.' })
    }
  }, [addMsg])

  // ── Mic (Web Speech API) ────────────────────────────────────────────────────
  const startListening = useCallback(() => {
    if (!speechSupported || listening) return

    const recognition = new SR()
    recognition.lang            = 'fil-PH'
    recognition.interimResults  = false
    recognition.maxAlternatives = 1
    recognition.continuous      = false

    recognition.onstart  = () => setListening(true)
    recognition.onend    = () => setListening(false)
    recognition.onerror  = () => setListening(false)

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript
      sendTranscript(transcript)
    }

    sr.current = recognition
    recognition.start()
  }, [listening, sendTranscript])

  const stopListening = useCallback(() => {
    sr.current?.stop()
    setListening(false)
  }, [])

  // ── Text fallback submit ────────────────────────────────────────────────────
  const submitText = () => {
    if (!textInput.trim()) return
    sendTranscript(textInput)
    setTextInput('')
  }

  // ── Status dot color ────────────────────────────────────────────────────────
  const statusColor = {
    connected:    'bg-emerald-400',
    connecting:   'bg-yellow-400 animate-pulse',
    disconnected: 'bg-gray-500',
    error:        'bg-red-400',
  }[wsStatus] ?? 'bg-gray-500'

  return (
    <>
      {/* Chat panel */}
      {open && (
        <div className="fixed bottom-24 right-6 w-80 bg-gray-800 rounded-2xl shadow-2xl
                        border border-gray-700 flex flex-col z-40"
             style={{ height: '440px' }}>
          {/* Header */}
          <div className="flex items-center justify-between px-4 py-3
                          border-b border-gray-700 shrink-0">
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold text-white">Voice Assistant</span>
              <span className={`w-2 h-2 rounded-full ${statusColor}`} title={wsStatus} />
            </div>
            <span className="text-xs text-gray-500 capitalize">{wsStatus}</span>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto px-3 py-3">
            {messages.length === 0 && (
              <div className="flex items-center justify-center h-full">
                <p className="text-xs text-gray-600 text-center leading-relaxed">
                  {speechSupported
                    ? 'Pindutin ang mikropono at magsalita ng utos sa Filipino.'
                    : 'I-type ang utos mo sa Filipino.'}
                </p>
              </div>
            )}
            {messages.map(msg => <Bubble key={msg.id} msg={msg} />)}
            <div ref={bottomRef} />
          </div>

          {/* Input row */}
          <div className="px-3 pb-3 pt-2 border-t border-gray-700 shrink-0">
            {!speechSupported && (
              <p className="text-xs text-yellow-500 mb-2">
                Web Speech API hindi supported — gamitin ang text input.
              </p>
            )}
            <div className="flex gap-2 items-center">
              {/* Text fallback */}
              <input
                type="text"
                value={textInput}
                onChange={e => setTextInput(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && submitText()}
                placeholder="I-type ang utos…"
                className="flex-1 bg-gray-700 text-white text-sm rounded-xl px-3 py-2
                           focus:ring-2 focus:ring-emerald-500 outline-none placeholder-gray-500"
              />

              {/* Mic button (inside panel) */}
              {speechSupported && (
                <button
                  onClick={listening ? stopListening : startListening}
                  disabled={wsStatus !== 'connected'}
                  className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0
                    transition-all ${listening
                      ? 'bg-red-600 hover:bg-red-500 animate-pulse'
                      : wsStatus === 'connected'
                        ? 'bg-emerald-600 hover:bg-emerald-500'
                        : 'bg-gray-600 cursor-not-allowed'
                    }`}
                  title={listening ? 'Stop' : 'Speak'}
                >
                  <span className="text-sm">{listening ? '■' : '♪'}</span>
                </button>
              )}

              {/* Send text button */}
              <button
                onClick={submitText}
                disabled={!textInput.trim() || wsStatus !== 'connected'}
                className="w-9 h-9 rounded-full bg-emerald-700 hover:bg-emerald-600
                           disabled:bg-gray-600 disabled:cursor-not-allowed
                           flex items-center justify-center shrink-0 transition-colors"
                title="Send"
              >
                <span className="text-sm">→</span>
              </button>
            </div>

            {listening && (
              <p className="text-xs text-red-400 mt-1.5 text-center animate-pulse">
                Nakikinig…
              </p>
            )}
          </div>
        </div>
      )}

      {/* Floating trigger button */}
      <button
        onClick={() => setOpen(o => !o)}
        className={`fixed bottom-6 right-6 w-14 h-14 rounded-full shadow-lg z-50
                    flex items-center justify-center text-white text-2xl
                    transition-all hover:scale-110
                    ${open
                      ? 'bg-gray-600 hover:bg-gray-500'
                      : listening
                        ? 'bg-red-600 hover:bg-red-500 animate-pulse'
                        : 'bg-emerald-600 hover:bg-emerald-500'
                    }`}
        title={open ? 'Close voice assistant' : 'Open voice assistant'}
      >
        {open ? '✕' : '♪'}
      </button>

      {/* Unread dot when panel is closed and new messages arrived */}
      {!open && messages.length > 0 && (
        <span className="fixed bottom-18 right-6 w-3 h-3 bg-red-500 rounded-full
                         border-2 border-gray-900 z-50 pointer-events-none" />
      )}
    </>
  )
}
