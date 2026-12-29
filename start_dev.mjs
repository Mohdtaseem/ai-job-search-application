import { spawn, spawnSync } from 'node:child_process'
import { createWriteStream } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

const rootDir = resolve(dirname(fileURLToPath(import.meta.url)))
const frontendDir = resolve(rootDir, 'frontend')
const backendDir = resolve(rootDir, 'backend')

function startService(name) {
  try {
    spawnSync('service', [name, 'start'], { stdio: 'ignore' })
  } catch {
    return
  }
}

async function apiIsReady() {
  try {
    const response = await fetch('http://127.0.0.1:8000/health')
    return response.ok
  } catch {
    return false
  }
}

function wait(milliseconds) {
  return new Promise((resolvePromise) => setTimeout(resolvePromise, milliseconds))
}

startService('postgresql')
startService('redis-server')

let backendProcess = null
if (!(await apiIsReady())) {
  const dependencies = spawnSync('python3', ['-c', 'import fastapi, sqlalchemy, uvicorn'], { stdio: 'ignore' })
  if (dependencies.status === 0) {
    const backendLog = createWriteStream('/tmp/ai-job-search-backend.log', { flags: 'a' })
    backendProcess = spawn('python3', ['-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8000'], {
      cwd: backendDir,
      stdio: ['ignore', backendLog, backendLog],
    })

    for (let attempt = 0; attempt < 30 && !(await apiIsReady()); attempt += 1) {
      await wait(1000)
    }
  } else {
    console.error('The API dependencies are not installed; registration requires the backend.')
  }
}

const install = spawnSync('npm', ['install', '--prefix', 'frontend', '--no-audit', '--no-fund'], {
  cwd: rootDir,
  stdio: 'inherit',
})

if (install.status !== 0) {
  process.exit(install.status ?? 1)
}

const frontendProcess = spawn(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '0.0.0.0'], {
  cwd: frontendDir,
  env: process.env,
  stdio: 'inherit',
})

function stopBackend() {
  if (backendProcess && !backendProcess.killed) {
    backendProcess.kill('SIGTERM')
  }
}

process.on('SIGINT', () => {
  frontendProcess.kill('SIGINT')
  stopBackend()
})
process.on('SIGTERM', () => {
  frontendProcess.kill('SIGTERM')
  stopBackend()
})

frontendProcess.on('exit', (code, signal) => {
  stopBackend()
  process.exit(code ?? (signal ? 1 : 0))
})
