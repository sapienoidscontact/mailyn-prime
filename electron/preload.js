'use strict'
const { contextBridge, shell } = require('electron')

contextBridge.exposeInMainWorld('electronAPI', {
  openExternal: url => shell.openExternal(url),
  platform: process.platform,
})
