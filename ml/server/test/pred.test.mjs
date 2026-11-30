// รัน: node --test "server/test/*.test.mjs"
// ผลทำนายของโมเดล (data/pred/<บริษัท>.json) ต้องใช้กฎสิทธิ์เดียวกับ meta/ และ lo/ : ลูกค้าเห็นเฉพาะบริษัทตัวเอง
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { createApp } from '../app.mjs'
import { hashPassword } from '../lib/auth.mjs'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'pt-pred-'))
const data = path.join(tmp, 'data'), acc = path.join(tmp, 'acc')
for (const d of ['meta', 'lo', 'pred', 'ml/features', 'labels']) fs.mkdirSync(path.join(data, d), { recursive: true })
fs.writeFileSync(path.join(data, 'manifest.json'), JSON.stringify({ updated: 'x', companies: [{ name: 'AAA', devices: [] }, { name: 'BBB', devices: [] }] }))
for (const c of ['AAA', 'BBB']) {
  fs.writeFileSync(path.join(data, c + '.json'), JSON.stringify([{ c }]))
  fs.writeFileSync(path.join(data, 'pred', c + '.json'), JSON.stringify({ generated: 'x', classifier: null, anomaly: null, pending: 0, captures: { 'd|t': { label: 'secret-' + c } } }))
}
fs.writeFileSync(path.join(data, 'labels', 'AAA.json'), '"private-labels"')
fs.writeFileSync(path.join(data, 'ml', 'features', 'AAA.npz'), 'private-features')
fs.writeFileSync(path.join(tmp, 'outside.json'), '"leak"')

const { server, store } = createApp({ dataDir: data, accountsDir: acc, distDir: '', platform: 'Patineer', secureCookie: false })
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
  return { status: r.status, text: await r.text(), cookie: (r.headers.get('set-cookie') || '').split(';')[0] }
}
const login = (company, username) => call('POST', '/api/login', { body: { company, username, password: 'correct-horse-9' } })
test.after(() => { server.close(); fs.rmSync(tmp, { recursive: true, force: true }) })

test('ไม่ล็อกอิน = อ่านผลทำนายไม่ได้', async () => {
  assert.equal((await call('GET', '/api/data/pred/AAA.json')).status, 401)
})
test('ลูกค้า A อ่านผลทำนายของ A ได้ แต่ของ B ไม่ได้ (รวมสะกดตัวพิมพ์ต่าง)', async () => {
  const { cookie } = await login('AAA', 'alice')
  const mine = await call('GET', '/api/data/pred/AAA.json', { cookie })
  assert.equal(mine.status, 200); assert.ok(mine.text.includes('secret-AAA'))
  for (const p of ['/api/data/pred/BBB.json', '/api/data/pred/bbb.json']) {
    const r = await call('GET', p, { cookie }); assert.equal(r.status, 403, p); assert.ok(!r.text.includes('secret-BBB'))
  }
})
test('แอดมินทีมอ่านผลทำนายได้ทุกบริษัท', async () => {
  const { cookie } = await login('Patineer', 'root')
  for (const c of ['AAA', 'BBB']) assert.equal((await call('GET', `/api/data/pred/${c}.json`, { cookie })).status, 200)
})
test('pred/ ไม่เปิดช่องให้ path traversal หรืออ่านโฟลเดอร์ ml/labels', async () => {
  const { cookie } = await login('AAA', 'alice')
  for (const p of ['/api/data/pred/..%2Foutside.json', '/api/data/pred/%2e%2e%2fAAA.json', '/api/data/pred/..%5cAAA.json', '/api/data/pred/AAA%00.json', '/api/data/pred/.hidden.json',
    '/api/data/ml/features/AAA.npz', '/api/data/labels/AAA.json', '/api/data/pred/pred/AAA.json', '/api/data/pred/meta/AAA.json']) {
    const r = await call('GET', p, { cookie })
    assert.ok([400, 403, 404].includes(r.status), p + ' -> ' + r.status)
    assert.ok(!/leak|private-/.test(r.text), p)
  }
})
test('ลูกค้าอ่านผลทำนายของบริษัทที่ไม่มีไฟล์ = 404 (ไม่พัง)', async () => {
  fs.rmSync(path.join(data, 'pred', 'AAA.json'))
  const { cookie } = await login('AAA', 'alice')
  assert.equal((await call('GET', '/api/data/pred/AAA.json', { cookie })).status, 404)
})
