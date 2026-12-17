// Shared by the bridge daemon, the hook forwarder and the per-session inbox relay:
// where the bridge keeps its state, how to reach it, and how to start it.
import { spawn } from 'node:child_process'
import crypto from 'node:crypto'
import fs from 'node:fs'
import http from 'node:http'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const VERSION = '0.2.15'
export const WINDOWS = process.platform === 'win32'
export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

// The Mac's language, for what the plugin prints there: German where the
// locale's language is German, English otherwise. What goes to the car follows
// the car's language instead (the bridge's carLang).
export function macLang(env = process.env) {
  const locale = env.LC_ALL || env.LC_MESSAGES || env.LANG || Intl.DateTimeFormat().resolvedOptions().locale
  return /^de([_.@-]|$)/i.test(String(locale || '')) ? 'de' : 'en'
}

// The plugin data directory survives plugin updates and goes with an uninstall.
// Hooks and MCP servers get it in their environment, slash commands pass --data.
export function dataDir(argv = process.argv) {
  const flag = argv.indexOf('--data')
  const dir =
    (flag > 0 && argv[flag + 1]) ||
    process.env.COILSHIFT_BRIDGE_DATA ||
    process.env.CLAUDE_PLUGIN_DATA ||
    path.join(os.homedir(), '.claude', 'plugins', 'data', 'coilshift-appenetic')
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
  return dir
}

// A Unix socket path has about 104 bytes on macOS. A data directory too deep for
// that gets a short private directory of its own, derived from its path, so every
// process finds the same sockets. Fixed under /tmp: Claude Code gives its child
// processes a TMPDIR of their own.
function socketDir(dir) {
  if (Buffer.byteLength(path.join(dir, 'bridge.sock')) <= 100) return dir
  const hash = crypto.createHash('sha256').update(path.resolve(dir)).digest('hex').slice(0, 12)
  const short = path.join('/tmp', `coilshift-${process.getuid()}-${hash}`)
  fs.mkdirSync(short, { recursive: true, mode: 0o700 })
  const info = fs.lstatSync(short)
  if (!info.isDirectory() || info.uid !== process.getuid()) throw new Error('unsafe socket directory ' + short)
  fs.chmodSync(short, 0o700)
  return short
}

// Windows has named pipes instead, in one namespace for all its users. Anyone can
// list their names and, while the bridge is down, open a pipe under its name. So
// the bridge proves itself with a secret from the data directory, which only the
// user can read; the name is a hash of it. The link makes the file appear whole
// and only once, though hooks and relays may ask for it at the same time.
function pipeSecret(dir) {
  const file = path.join(dir, 'pipe.id')
  if (!fs.existsSync(file)) {
    const id = crypto.randomBytes(16).toString('hex')
    const draft = `${file}.${id}`
    fs.writeFileSync(draft, id, { mode: 0o600 })
    try {
      fs.linkSync(draft, file)
    } catch (error) {
      if (error.code !== 'EEXIST') throw error
    } finally {
      fs.rmSync(draft, { force: true })
    }
  }
  const id = fs.readFileSync(file, 'utf8')
  if (!/^[0-9a-f]{32}$/.test(id)) throw new Error('invalid pipe secret in ' + file)
  return id
}

const pipeName = (dir) => crypto.createHash('sha256').update('coilshift pipe name ' + pipeSecret(dir)).digest('hex').slice(0, 32)
// proof is the bridge's answer to a nonce, which nobody without the secret has.
// A session relay asks for one of its own kind, so /ping cannot answer for it.
export const proof = (dir, nonce) => crypto.createHmac('sha256', pipeSecret(dir)).update('coilshift bridge ' + nonce).digest('hex')

const localPath = (dir, name) => (WINDOWS ? `\\\\.\\pipe\\LOCAL\\coilshift-${pipeName(dir)}-${name}` : path.join(socketDir(dir), `${name}.sock`))
export const socketPath = (dir) => localPath(dir, 'bridge')
export const relaySocketPath = (dir) => localPath(dir, 'relay')

// One HTTP request to the bridge's local socket. Resolves {status, body}. On
// Windows the bridge first proves itself, and the request goes out on that same
// connection or not at all, so no other process can step in between.
export async function local(dir, method, route, body, timeoutMs = 3000) {
  if (!WINDOWS) return request(dir, method, route, body, timeoutMs)
  const agent = new http.Agent({ keepAlive: true, maxSockets: 1 })
  try {
    const nonce = crypto.randomBytes(16).toString('hex')
    let proven
    const ping = await request(dir, 'GET', '/ping?nonce=' + nonce, undefined, 1500, agent, (socket) => {
      proven = socket
      return true
    })
    if (!ping.body || ping.body.proof !== proof(dir, nonce)) throw new Error('not the bridge')
    if (route === '/ping') return ping
    return await request(dir, method, route, body, timeoutMs, agent, (socket) => socket === proven)
  } finally {
    agent.destroy()
  }
}

// accept says whether the request may go out on the socket it got.
function request(dir, method, route, body, timeoutMs, agent, accept = () => true) {
  return new Promise((resolve, reject) => {
    const data = body === undefined ? undefined : Buffer.from(JSON.stringify(body))
    const req = http.request(
      {
        socketPath: socketPath(dir),
        agent,
        method,
        path: route,
        headers: data ? { 'Content-Type': 'application/json', 'Content-Length': data.length } : {},
      },
      (res) => {
        const chunks = []
        res.on('data', (c) => chunks.push(c))
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8')
          let parsed = null
          try {
            parsed = text ? JSON.parse(text) : null
          } catch {
            parsed = null
          }
          resolve({ status: res.statusCode, body: parsed })
        })
      },
    )
    if (timeoutMs > 0) req.setTimeout(timeoutMs, () => req.destroy(new Error('timeout')))
    req.on('error', reject)
    req.on('socket', (socket) => {
      if (!accept(socket)) return req.destroy(new Error('the connection to the bridge changed'))
      req.end(data)
    })
  })
}

export async function running(dir) {
  return (await daemonVersion(dir)) !== ''
}

// daemonVersion is the version of the daemon that answers, '' for none.
async function daemonVersion(dir) {
  try {
    const answer = await local(dir, 'GET', '/ping', undefined, 1500)
    return answer.status === 200 ? String((answer.body && answer.body.version) || '0') : ''
  } catch {
    return ''
  }
}

// older says whether version a comes before b (dotted numbers).
export function older(a, b) {
  const x = String(a).split('.').map((n) => parseInt(n, 10) || 0)
  const y = String(b).split('.').map((n) => parseInt(n, 10) || 0)
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) < (y[i] || 0)
  }
  return false
}

// Starts the daemon detached unless it answers already; waits until it does.
// A daemon of an older plugin version is stopped and replaced, so an update
// takes effect with the next session. A newer one stays, for sessions that
// still run the old plugin.
export async function ensureBridge(dir, waitMs = 4000) {
  const version = await daemonVersion(dir)
  if (version && !older(version, VERSION)) return true
  if (version) {
    await local(dir, 'POST', '/stop', {}).catch(() => {})
    const until = Date.now() + 3000
    while (Date.now() < until && (await running(dir))) await new Promise((r) => setTimeout(r, 100))
  }
  const log = fs.openSync(path.join(dir, 'bridge.log'), 'a', 0o600)
  const child = spawn(process.execPath, [path.join(ROOT, 'bin', 'coilshift-bridge.mjs'), 'serve', '--data', dir], {
    detached: true,
    windowsHide: true,
    stdio: ['ignore', log, log],
    env: { ...process.env, COILSHIFT_BRIDGE_DATA: dir },
    cwd: os.homedir(),
  })
  child.unref()
  fs.closeSync(log)
  const until = Date.now() + waitMs
  while (Date.now() < until) {
    await new Promise((r) => setTimeout(r, 150))
    if (await running(dir)) return true
  }
  return false
}
