// รัน: node --test "server/test/*.test.mjs"   (ต้องมี Python ที่ import ml ได้: ตั้ง VG_LABEL_PY ถ้า python ใน PATH ไม่ใช่ตัวที่ใช้กับโปรเจกต์)
// ตรวจ /api/labels : สิทธิ์ (ไม่ล็อกอิน/คนละบริษัท/ไม่มี labels.edit) · บันทึก-อ่าน-ลบ จริงผ่าน ml/label_api.py · กัน path traversal · ไม่มี Python = 404 เหมือนเดิม
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createApp } from '../app.mjs'
import { createLabels } from '../labels.mjs'
import { hashPassword } from '../lib/auth.mjs'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
const PY = process.env.VG_LABEL_PY || (process.platform === 'win32' ? 'python' : 'python3')
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'pt-labels-'))
const data = path.join(tmp, 'data'), acc = path.join(tmp, 'acc')
fs.mkdirSync(path.join(data, 'labels'), { recursive: true })
fs.writeFileSync(path.join(data, 'manifest.json'), JSON.stringify({ updated: 'x', companies: [{ name: 'AAA', devices: [] }, { name: 'BBB', devices: [] }] }))

const labels = createLabels({ python: PY, root, dataDir: data })
const { server, store } = createApp({ dataDir: data, accountsDir: acc, distDir: '', platform: 'Patineer', secureCookie: false, labels })
const mk = async (company, username, role) => {
  if (!store.companyByName(company)) store.addCompany(company)
  return store.addUser({ company, username, role, hash: await hashPassword('correct-horse-9'), mustChange: false })
}
await mk('Patineer', 'root', 'platform_admin'); await mk('AAA', 'alice', 'viewer'); await mk('BBB', 'bob', 'viewer')
await new Promise(r => server.listen(0, '127.0.0.1', r))
const base = `http://127.0.0.1:${server.address().port}`
const H = { 'Content-Type': 'application/json', 'X-Requested-With': 'patineer' }
const call = async (method, p, { body, cookie } = {}) => {
  const r = await fetch(base + p, { method, headers: { ...H, ...(cookie ? { Cookie: cookie } : {}) }, body: body ? JSON.stringify(body) : undefined })
  const text = await r.text(); let json = null; try { json = JSON.parse(text) } catch {}
  return { status: r.status, text, json, cookie: (r.headers.get('set-cookie') || '').split(';')[0] }
}
const login = (company, username) => call('POST', '/api/login', { body: { company, username, password: 'correct-horse-9' } })
test.after(() => { server.close(); fs.rmSync(tmp, { recursive: true, force: true }) })

const L = { dv: 'DV-A', from: '2026-01-01T00:00', to: '2026-01-02T00:00', cls: 'Unbalance', evidence: 'confirmed' }

test('ไม่ล็อกอิน = 401', async () => {
  assert.equal((await call('GET', '/api/labels/AAA')).status, 401)
})
test('ผู้ใช้ทั่วไปอ่าน label บริษัทตัวเองได้ แต่เขียน/ลบไม่ได้ (ไม่มี labels.edit)', async () => {
  const { cookie } = await login('AAA', 'alice')
  const g = await call('GET', '/api/labels/AAA', { cookie })
  assert.equal(g.status, 200); assert.deepEqual(g.json.items, []); assert.ok(g.json.classes.includes('Unbalance'))
  assert.equal((await call('POST', '/api/labels/AAA', { cookie, body: L })).status, 403)
  assert.equal((await call('DELETE', '/api/labels/AAA/xyz', { cookie })).status, 403)
})
test('คนละบริษัท = 403 (อ่านก็ไม่ได้)', async () => {
  const { cookie } = await login('AAA', 'alice')
  assert.equal((await call('GET', '/api/labels/BBB', { cookie })).status, 403)
})
test('ทีมแพลตฟอร์ม: บันทึก -> อ่าน -> แก้ -> ลบ ผ่าน Python จริง และ label ถูกเก็บใน data/labels', async () => {
  const { cookie } = await login('Patineer', 'root')
  const sv = await call('POST', '/api/labels/BBB', { cookie, body: L })
  assert.equal(sv.status, 200, sv.text); const id = sv.json.item.id
  assert.equal(sv.json.item.cls, 'Unbalance'); assert.ok(id)
  assert.ok(fs.existsSync(path.join(data, 'labels', 'BBB.json')))
  const g = await call('GET', '/api/labels/BBB', { cookie }); assert.equal(g.json.items.length, 1)
  const ed = await call('POST', '/api/labels/BBB', { cookie, body: { ...L, id, cls: 'Bearing - Outer race' } })
  assert.equal(ed.status, 200, ed.text); assert.equal(ed.json.item.cls, 'Bearing - Outer race')
  assert.equal((await call('GET', '/api/labels/BBB', { cookie })).json.items.length, 1)           // แก้ตัวเดิม ไม่เพิ่ม
  assert.equal((await call('DELETE', `/api/labels/BBB/${id}`, { cookie })).status, 200)
  assert.equal((await call('GET', '/api/labels/BBB', { cookie })).json.items.length, 0)
})
test('label ไม่ถูกต้อง = 400 พร้อมข้อความ ไม่ใช่ 500', async () => {
  const { cookie } = await login('Patineer', 'root')
  const r = await call('POST', '/api/labels/BBB', { cookie, body: { dv: 'DV-A', cls: '' } })
  assert.equal(r.status, 400, r.text)
})
test('path traversal / ชื่อแปลก ๆ ถูกปฏิเสธ', async () => {
  const { cookie } = await login('Patineer', 'root')
  for (const p of ['/api/labels/..%2Fx', '/api/labels/%2e%2e', '/api/labels/BBB/..%2F..%2Fx', '/api/labels/BBB%00', '/api/labels/BBB/a/b', '/api/labels/.hidden']) {
    const r = await call('GET', p, { cookie }); assert.ok([400, 403, 404].includes(r.status), p + ' -> ' + r.status)
  }
  assert.ok(!fs.existsSync(path.join(tmp, 'x.json')))
})
test('ไม่มี Python = /api/labels ตอบ 404 เหมือนก่อนเพิ่มฟีเจอร์ (หน้าเว็บบอกว่ายังไม่รองรับ)', async () => {
  const off = createApp({ dataDir: data, accountsDir: path.join(tmp, 'acc-off'), distDir: '', platform: 'Patineer', secureCookie: false, labels: createLabels({ python: '', root, dataDir: data }) })
  try {
    off.store.addCompany('Patineer')
    off.store.addUser({ company: 'Patineer', username: 'root', role: 'platform_admin', hash: await hashPassword('correct-horse-9'), mustChange: false })
    await new Promise(r => off.server.listen(0, '127.0.0.1', r))
    const b = `http://127.0.0.1:${off.server.address().port}`
    const lg = await fetch(b + '/api/login', { method: 'POST', headers: H, body: JSON.stringify({ company: 'Patineer', username: 'root', password: 'correct-horse-9' }) })
    assert.equal(lg.status, 200)
    const cookie = (lg.headers.get('set-cookie') || '').split(';')[0]
    const r = await fetch(b + '/api/labels/AAA', { headers: { ...H, Cookie: cookie } })
    assert.equal(r.status, 404)
  } finally { off.server.close() }                       // ปิดเสมอ แม้ assert ล้ม ไม่งั้นทั้งชุดค้าง
})
