'use strict'
// Launches Electron for dev mode, clearing env vars set by the VSCode extension
// that would otherwise make Electron run as plain Node.js
const { spawn } = require('child_process')
const path = require('path')

const electronBin = require('electron')
const env = { ...process.env, PALAWAN_DEV: '1' }
delete env.ELECTRON_RUN_AS_NODE

const proc = spawn(electronBin, [path.join(__dirname, '..')], {
  stdio: 'inherit',
  env,
})

proc.on('exit', code => process.exit(code ?? 0))
