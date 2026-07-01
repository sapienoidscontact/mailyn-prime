'use strict'
const { contextBridge, shell } = require('electron')

function _safeOpenExternal(url) {
  // Only allow http/https — blocks file://, javascript:, and custom protocol attacks.
  let parsed
  try { parsed = new URL(url) } catch { return Promise.resolve() }
  if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') return Promise.resolve()
  return shell.openExternal(url)
}

contextBridge.exposeInMainWorld('electronAPI', {
  openExternal: url => _safeOpenExternal(url),
  platform: process.platform,
})
