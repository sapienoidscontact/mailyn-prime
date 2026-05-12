'use strict'

const { app, BrowserWindow, Tray, Menu, nativeImage, dialog, shell, globalShortcut } = require('electron')
const { spawn } = require('child_process')
const path  = require('path')
const http  = require('http')
const fs    = require('fs')

const DEV = !!process.env.PALAWAN_DEV

const PORT     = 8765
const VITE_URL = 'http://localhost:5173'
const APP_URL  = DEV ? VITE_URL : `http://localhost:${PORT}/`

let mainWindow   = null
let tray         = null
let backend      = null
let isQuitting   = false

// ── Paths ─────────────────────────────────────────────────────────────────────
function backendExePath() {
  return app.isPackaged
    ? path.join(process.resourcesPath, 'backend-server.exe')
    : path.join(__dirname, '..', 'dist-backend', 'backend-server.exe')
}

function iconPath() {
  return path.join(__dirname, '..', 'installer-assets', 'icon.ico')
}

// ── Window state persistence ──────────────────────────────────────────────────
function stateFile() {
  return path.join(app.getPath('userData'), 'window-state.json')
}

function loadWinState() {
  try { return JSON.parse(fs.readFileSync(stateFile(), 'utf-8')) }
  catch { return { width: 1280, height: 820 } }
}

function saveWinState(win) {
  try { fs.writeFileSync(stateFile(), JSON.stringify(win.getBounds())) } catch {}
}

// ── Backend process ───────────────────────────────────────────────────────────
function startBackend() {
  const exe = backendExePath()
  if (!fs.existsSync(exe)) {
    dialog.showErrorBox('Palawan Creator',
      `Backend not found:\n${exe}\n\nRun scripts\\build-all.bat first.`)
    app.quit(); return
  }

  const dataDir = path.join(app.getPath('userData'), 'data')
  backend = spawn(exe, [], {
    env: {
      ...process.env,
      PALAWAN_DATA_DIR: dataDir,
      PALAWAN_PORT:     String(PORT),
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  })

  backend.stdout.on('data', d => {
    const line = d.toString().trim()
    console.log('[backend]', line)
  })
  backend.stderr.on('data', d => console.error('[backend-err]', d.toString().trim()))
  backend.on('exit', code => {
    if (!isQuitting) console.warn('[backend] exited with code', code)
  })
}

function waitForBackend(timeout = 30000) {
  return new Promise((resolve, reject) => {
    const deadline = Date.now() + timeout
    function attempt() {
      const req = http.get(`http://127.0.0.1:${PORT}/api/health`, res => {
        if (res.statusCode === 200) { resolve(); return }
        res.resume(); retry()
      })
      req.on('error', retry)
      req.setTimeout(1000, () => { req.destroy(); retry() })
    }
    function retry() {
      if (Date.now() > deadline) { reject(new Error('Backend did not start within 30 s')); return }
      setTimeout(attempt, 400)
    }
    attempt()
  })
}

// ── Splash screen ─────────────────────────────────────────────────────────────
function createSplash() {
  const splash = new BrowserWindow({
    width: 420, height: 280,
    frame: false, transparent: false,
    resizable: false, center: true,
    backgroundColor: '#111827',
    webPreferences: { contextIsolation: true },
  })
  splash.loadURL(`data:text/html,${encodeURIComponent(`
    <!DOCTYPE html>
    <html>
    <head><style>
      *{margin:0;padding:0;box-sizing:border-box}
      body{background:#111827;color:#f9fafb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
           display:flex;flex-direction:column;align-items:center;justify-content:center;height:100vh;gap:20px}
      h1{font-size:22px;font-weight:700;color:#fff}
      p{font-size:13px;color:#9ca3af}
      .bar{width:200px;height:4px;background:#1f2937;border-radius:2px;overflow:hidden}
      .fill{height:100%;background:#059669;border-radius:2px;animation:fill 20s linear forwards}
      @keyframes fill{from{width:0}to{width:100%}}
    </style></head>
    <body>
      <h1>Palawan Creator</h1>
      <p>Starting server…</p>
      <div class="bar"><div class="fill"></div></div>
      <p style="font-size:11px;color:#4b5563">Puerto Princesa, Palawan</p>
    </body>
    </html>
  `)}`)
  return splash
}

// ── Main window ───────────────────────────────────────────────────────────────
function createMainWindow() {
  const state = loadWinState()
  mainWindow = new BrowserWindow({
    ...state,
    minWidth:  960,
    minHeight: 640,
    title:     'Palawan Creator',
    icon:      iconPath(),
    backgroundColor: '#111827',
    show: false,
    webPreferences: {
      preload:          path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration:  false,
      webSecurity:      !DEV,   // allow Vite proxy in dev
    },
  })

  mainWindow.setMenuBarVisibility(false)
  mainWindow.loadURL(APP_URL)

  mainWindow.once('ready-to-show', () => {
    mainWindow.show()
    mainWindow.focus()
    // Always enable reload shortcut
    globalShortcut.register('F5', () => mainWindow?.webContents.reloadIgnoringCache())
    globalShortcut.register('CommandOrControl+R', () => mainWindow?.webContents.reloadIgnoringCache())
  })

  mainWindow.on('close', e => {
    if (!isQuitting) {
      e.preventDefault()
      mainWindow.hide()
    } else {
      saveWinState(mainWindow)
    }
  })

  mainWindow.on('closed', () => { mainWindow = null })
  return mainWindow
}

// ── System tray ───────────────────────────────────────────────────────────────
function createTray() {
  const ico = nativeImage.createFromPath(iconPath())
  tray = new Tray(ico.resize({ width: 16, height: 16 }))
  tray.setToolTip('Palawan Creator')

  const menu = Menu.buildFromTemplate([
    {
      label: 'Open Palawan Creator',
      click: () => {
        if (mainWindow) { mainWindow.show(); mainWindow.focus() }
        else createMainWindow()
      },
    },
    { type: 'separator' },
    {
      label: 'Check for Updates…',
      click: () => { try { require('./updater').checkManually() } catch {} },
    },
    { type: 'separator' },
    {
      label: 'Quit',
      click: () => { isQuitting = true; app.quit() },
    },
  ])

  tray.setContextMenu(menu)
  tray.on('double-click', () => {
    if (mainWindow) { mainWindow.show(); mainWindow.focus() }
    else createMainWindow()
  })
}

// ── Single instance lock ──────────────────────────────────────────────────────
if (!app.requestSingleInstanceLock()) {
  app.quit()
  process.exit(0)
}

app.on('second-instance', () => {
  if (mainWindow) { mainWindow.show(); mainWindow.focus() }
})

function waitForURL(url, timeout = 30000) {
  return new Promise((resolve, reject) => {
    const deadline = Date.now() + timeout
    function attempt() {
      const req = http.get(url, res => { res.resume(); resolve() })
      req.on('error', retry)
      req.setTimeout(1000, () => { req.destroy(); retry() })
    }
    function retry() {
      if (Date.now() > deadline) { reject(new Error(`Timed out waiting for ${url}`)); return }
      setTimeout(attempt, 400)
    }
    attempt()
  })
}

// ── App lifecycle ─────────────────────────────────────────────────────────────
app.whenReady().then(async () => {
  if (!DEV) startBackend()
  createTray()

  if (DEV) {
    console.log('[dev] waiting for backend + Vite…')
    try {
      // Wait for both: FastAPI must be up for API calls, Vite for the UI
      await Promise.all([
        waitForBackend(30000),
        waitForURL(VITE_URL, 30000),
      ])
    } catch (err) {
      dialog.showErrorBox('Dev Mode — Startup Error',
        `${err.message}\n\nRun "npm run dev" and wait for both servers to be ready.`)
      isQuitting = true; app.quit(); return
    }
    console.log('[dev] ready — loading', VITE_URL)
    createMainWindow()
    mainWindow.webContents.once('did-finish-load', () => {
      mainWindow.webContents.openDevTools({ mode: 'detach' })
    })
    globalShortcut.register('F5',                 () => mainWindow?.webContents.reloadIgnoringCache())
    globalShortcut.register('CommandOrControl+R', () => mainWindow?.webContents.reloadIgnoringCache())
    globalShortcut.register('F12', () => {
      if (mainWindow?.webContents.isDevToolsOpened()) mainWindow.webContents.closeDevTools()
      else mainWindow?.webContents.openDevTools({ mode: 'detach' })
    })
    return
  }

  const splash = createSplash()
  try {
    await waitForBackend(30000)
    splash.destroy()
    createMainWindow()
    const { startAutoUpdater } = require('./updater')
    startAutoUpdater()
  } catch (err) {
    splash.destroy()
    dialog.showErrorBox('Palawan Creator — Startup Error',
      `${err.message}\n\nCheck: %APPDATA%\\PalawanCreator\\`)
    isQuitting = true
    app.quit()
  }
})

app.on('window-all-closed', e => {
  // Keep running in tray — don't quit
  e.preventDefault()
})

app.on('before-quit', () => {
  isQuitting = true
  if (backend) {
    backend.kill('SIGTERM')
    setTimeout(() => { try { backend.kill('SIGKILL') } catch {} }, 3000)
  }
})
