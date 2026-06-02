'use strict'

const { autoUpdater } = require('electron-updater')
const { dialog, BrowserWindow } = require('electron')

let checking = false

autoUpdater.autoDownload        = false
autoUpdater.autoInstallOnAppQuit = true
autoUpdater.allowPrerelease      = false

// ── Event handlers ────────────────────────────────────────────────────────────

autoUpdater.on('checking-for-update', () => {
  console.log('[updater] checking…')
})

autoUpdater.on('update-not-available', () => {
  console.log('[updater] up to date')
  checking = false
})

autoUpdater.on('update-available', info => {
  checking = false
  console.log('[updater] update available:', info.version)
  const win = BrowserWindow.getAllWindows()[0]
  const pkg = require('../package.json')

  dialog.showMessageBox(win ?? null, {
    type:      'info',
    title:     'Update Available — Palawan Creator',
    message:   `Version ${info.version} is ready to download.`,
    detail:    `You are on v${pkg.version}.\n\nThe update will install in the background and apply on next restart.`,
    buttons:   ['Download Now', 'Later'],
    defaultId: 0,
    icon:      require('path').join(__dirname, '..', 'installer-assets', 'icon.png'),
  }).then(({ response }) => {
    if (response === 0) autoUpdater.downloadUpdate()
  })
})

autoUpdater.on('download-progress', progress => {
  const win = BrowserWindow.getAllWindows()[0]
  if (!win) return
  const pct = Math.round(progress.percent)
  win.setProgressBar(pct / 100)
  win.setTitle(`Downloading update… ${pct}%`)
  console.log(`[updater] download ${pct}%`)
})

autoUpdater.on('update-downloaded', info => {
  const win = BrowserWindow.getAllWindows()[0]
  if (win) { win.setProgressBar(-1); win.setTitle('Palawan Creator') }
  console.log('[updater] downloaded:', info.version)

  dialog.showMessageBox(win ?? null, {
    type:      'info',
    title:     'Update Ready — Palawan Creator',
    message:   `v${info.version} has been downloaded.`,
    detail:    'Click "Restart & Install" to apply the update now, or it will install automatically next time you close the app.',
    buttons:   ['Restart & Install', 'Later'],
    defaultId: 0,
  }).then(({ response }) => {
    if (response === 0) autoUpdater.quitAndInstall(false, true)
  })
})

autoUpdater.on('error', err => {
  checking = false
  // Silently ignore — update server may not be configured yet
  console.warn('[updater] error (ignored if not configured):', err.message)
})

// ── Public API ────────────────────────────────────────────────────────────────

function startAutoUpdater() {
  // First check 8 seconds after launch, then every 4 hours
  setTimeout(checkSilently, 8_000)
  setInterval(checkSilently, 4 * 60 * 60 * 1_000)
}

function checkSilently() {
  if (checking) return
  checking = true
  autoUpdater.checkForUpdates().catch(e => {
    checking = false
    console.warn('[updater] silent check failed:', e.message)
  })
}

function checkManually() {
  const win = BrowserWindow.getAllWindows()[0]
  autoUpdater.checkForUpdates().catch(() => {
    dialog.showMessageBox(win ?? null, {
      type:    'info',
      title:   'Check for Updates',
      message: 'Could not check for updates.',
      detail:  'Make sure you are connected to the internet. If this keeps happening, download the latest installer manually.',
    })
  })
}

module.exports = { startAutoUpdater, checkManually }
