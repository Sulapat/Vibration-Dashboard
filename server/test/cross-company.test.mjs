// รัน: node --test server/test/
// ทดสอบว่าผู้ใช้บริษัท A เข้าข้อมูล/เกณฑ์/ผู้ใช้ของบริษัท B ไม่ได้ ไม่ว่าทางไหน
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { createApp } from '../app.mjs'
import { hashPassword } from '../lib/auth.mjs'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'pt-'))
const data = path.join(tmp, 'data'), acc = path.join(tmp, 'acc')
fs.mkdirSync(path.join(data, 'meta'), { recursive: true }); fs.mkdirSync(path.join(data, 'lo'), { recursive: true })
fs.writeFileSync(path.join(data, 'manifest.json'), JSON.stringify({ updated: 'x', companies: [{ name: 'AAA', devices: [] }, { name: 'BBB', devices: [] }] }))
fs.writeFileSync(path.join(data, '_status.json'), JSON.stringify({ ok: true, lastOk: 'x', steps: { BBB: 'secret' } }))
for (const c of ['AAA', 'BBB']) { fs.writeFileSync(path.join(data, c + '.json'), JSON.stringify([{ c }])); fs.writeFileSync(path.join(data, 'meta', c + '.json'), '{}'); fs.writeFileSync(path.join(data, 'lo', c + '.json'), '{}') }
fs.writeFileSync(path.join(tmp, 'outside.json'), '"leak"')

const { server, store } = createApp({ dataDir: data, accountsDir: acc, distDir: '', platform: 'Patineer', secureCookie: false })
const mk = async (company, username, role, pw = 'correct-horse-9', mustChange = false) => {
  if (!store.companyByName(company)) store.addCompany(company)
  return store.addUser({ company, username, role, hash: await hashPassword(pw), mustChange })
}
await mk('Patineer', 'root', 'platform_admin')
await mk('AAA', 'alice', 'viewer'); await mk('AAA', 'adam', 'company_admin'); await mk('BBB', 'bob', 'viewer'); await mk('BBB', 'alice', 'viewer')
await mk('AAA', 'newbie', 'viewer', 'correct-horse-9', true)

await new Promise(r => server.listen(0, '127.0.0.1', r))
const base = `http://127.0.0.1:${server.address().port}`
const H = { 'Content-Type': 'application/json', 'X-Requested-With': 'patineer' }
const call = async (method, p, { body, cookie } = {}) => {
  const r = await fetch(base + p, { method, headers: { ...H, ...(cookie ? { Cookie: cookie } : {}) }, body: body ? JSON.stringify(body) : undefined })
  const text = await r.text(); let json; try { json = JSON.parse(text) } catch { json = null }
  return { status: r.status, json, text, cookie: (r.headers.get('set-cookie') || '').split(';')[0] }
}
const login = async (company, username, password = 'correct-horse-9') => (await call('POST', '/api/login', { body: { company, username, password } }))
test.after(() => { server.close(); fs.rmSync(tmp, { recursive: true, force: true }) })

test('ไม่ล็อกอิน = เข้าข้อมูลไม่ได้', async () => {
  for (const p of ['/api/data/manifest.json', '/api/data/AAA.json', '/api/me', '/api/criteria/AAA']) assert.equal((await call('GET', p)).status, 401, p)
})
test('ล็อกอินผิดทุกแบบได้ข้อความเดียวกัน', async () => {
  const a = await login('AAA', 'alice', 'wrong-password-1'), b = await login('AAA', 'nobody'), c = await login('ZZZ', 'alice')
  assert.deepEqual([a.status, b.status, c.status], [401, 401, 401])
  assert.equal(a.json.message, b.json.message); assert.equal(b.json.message, c.json.message)
})
test('username เดียวกันคนละบริษัทไม่ปนกัน', async () => {
  const a = await login('AAA', 'alice'), b = await login('BBB', 'alice')
  assert.equal(a.json.user.company, 'AAA'); assert.equal(b.json.user.company, 'BBB')
  assert.equal((await login('aaa', 'ALICE')).status, 200)   // ไม่สนตัวพิมพ์
})
test('ลูกค้า A เห็นเฉพาะข้อมูลบริษัท A', async () => {
  const { cookie } = await login('AAA', 'alice')
  const mf = await call('GET', '/api/data/manifest.json', { cookie })
  assert.deepEqual(mf.json.companies.map(c => c.name), ['AAA'])
  assert.equal((await call('GET', '/api/data/AAA.json', { cookie })).status, 200)
  assert.equal((await call('GET', '/api/data/meta/AAA.json', { cookie })).status, 200)
  for (const p of ['/api/data/BBB.json', '/api/data/meta/BBB.json', '/api/data/lo/BBB.json', '/api/data/bbb.json'])
    assert.equal((await call('GET', p, { cookie })).status, 403, p)
  const st = await call('GET', '/api/data/_status.json', { cookie })
  assert.ok(!st.text.includes('secret'))
})
test('path traversal / ชื่อแปลกถูกปฏิเสธ', async () => {
  const { cookie } = await login('AAA', 'alice')
  for (const p of ['/api/data/..%2Foutside.json', '/api/data/%2e%2e%2foutside.json', '/api/data/meta/..%2f..%2foutside.json', '/api/data/..%5coutside.json', '/api/data/.hidden.json', '/api/data/AAA%00.json']) {
    const r = await call('GET', p, { cookie }); assert.ok([400, 403, 404].includes(r.status), p + ' -> ' + r.status); assert.ok(!r.text.includes('leak'))
  }
})
test('เกณฑ์ ISO: A แก้ของ B ไม่ได้, viewer แก้ไม่ได้, company_admin แก้ของตัวเองได้', async () => {
  const crit = { items: [{ id: 'x', title: 't', classes: [] }], activeId: 'x' }
  const v = (await login('AAA', 'alice')).cookie, ad = (await login('AAA', 'adam')).cookie
  assert.equal((await call('PUT', '/api/criteria/AAA', { cookie: v, body: crit })).status, 403)
  assert.equal((await call('PUT', '/api/criteria/BBB', { cookie: ad, body: crit })).status, 403)
  assert.equal((await call('GET', '/api/criteria/BBB', { cookie: ad })).status, 403)
  assert.equal((await call('PUT', '/api/criteria/AAA', { cookie: ad, body: crit })).status, 200)
  assert.equal((await call('GET', '/api/criteria/AAA', { cookie: v })).json.activeId, 'x')
})
test('ลูกค้า (ทุก role) เรียก API ผู้ดูแลระบบไม่ได้', async () => {
  const v = (await login('AAA', 'alice')).cookie, ad = (await login('AAA', 'adam')).cookie
  const bob = store.findUser('BBB', 'bob'), alice = store.findUser('AAA', 'alice')
  for (const cookie of [v, ad]) {
    assert.equal((await call('GET', '/api/admin/users?company=AAA', { cookie })).status, 403)
    assert.equal((await call('GET', '/api/admin/users?company=BBB', { cookie })).status, 403)
    assert.equal((await call('GET', '/api/admin/companies', { cookie })).status, 403)
    assert.equal((await call('POST', '/api/admin/companies', { cookie, body: { name: 'CCC' } })).status, 403)
    assert.equal((await call('POST', '/api/admin/users', { cookie, body: { company: 'AAA', username: 'evil1', role: 'viewer' } })).status, 403)
    assert.equal((await call('POST', '/api/admin/users', { cookie, body: { company: 'BBB', username: 'evil2', role: 'viewer' } })).status, 403)
    assert.equal((await call('PATCH', '/api/admin/users/' + bob.id, { cookie, body: { disabled: true } })).status, 403)
    assert.equal((await call('PATCH', '/api/admin/users/' + alice.id, { cookie, body: { role: 'company_admin' } })).status, 403)   // ยกระดับสิทธิตัวเองไม่ได้
  }
  assert.ok(!store.findUser('AAA', 'evil1') && !store.findUser('BBB', 'evil2'))
})
test('แอดมินทีมสร้างบริษัท/ผู้ใช้ได้ และ role platform_admin สร้างในบริษัทลูกค้าไม่ได้', async () => {
  const root = (await login('Patineer', 'root')).cookie
  assert.equal((await call('POST', '/api/admin/companies', { cookie: root, body: { name: 'CCC' } })).status, 201)
  const mine = await call('POST', '/api/admin/users', { cookie: root, body: { company: 'CCC', username: 'carol', role: 'viewer' } })
  assert.equal(mine.status, 201); assert.ok(mine.json.initialPassword)
  assert.equal((await login('CCC', 'carol', mine.json.initialPassword)).status, 200)
  assert.equal((await call('POST', '/api/admin/users', { cookie: root, body: { company: 'CCC', username: 'boss', role: 'platform_admin' } })).status, 400)
})
test('แอดมินทีมเห็นทุกบริษัท', async () => {
  const { cookie } = await login('Patineer', 'root')
  assert.equal((await call('GET', '/api/data/manifest.json', { cookie })).json.companies.length, 2)
  assert.equal((await call('GET', '/api/data/BBB.json', { cookie })).status, 200)
})
test('บัญชีใหม่ต้องเปลี่ยนรหัสก่อนถึงจะเห็นข้อมูล และรหัสใหม่ต้องผ่านเกณฑ์', async () => {
  const { cookie } = await login('AAA', 'newbie')
  assert.equal((await call('GET', '/api/data/AAA.json', { cookie })).status, 403)
  assert.equal((await call('POST', '/api/me/password', { cookie, body: { current: 'correct-horse-9', next: 'short' } })).status, 400)
  const ok = await call('POST', '/api/me/password', { cookie, body: { current: 'correct-horse-9', next: 'another-long-pass-1' } })
  assert.equal(ok.status, 200)
  assert.equal((await call('GET', '/api/data/AAA.json', { cookie: ok.cookie })).status, 200)
  assert.equal((await call('GET', '/api/data/AAA.json', { cookie })).status, 401)   // เซสชันเก่าใช้ไม่ได้หลังเปลี่ยนรหัส
})
test('ปิดบัญชี = เซสชันเดิมใช้ไม่ได้ทันที', async () => {
  const { cookie } = await login('BBB', 'bob'), root = (await login('Patineer', 'root')).cookie
  assert.equal((await call('GET', '/api/me', { cookie })).status, 200)
  const bob = store.findUser('BBB', 'bob')
  assert.equal((await call('PATCH', '/api/admin/users/' + bob.id, { cookie: root, body: { disabled: true } })).status, 200)
  assert.equal((await call('GET', '/api/me', { cookie })).status, 401)
  assert.equal((await login('BBB', 'bob')).status, 401)
})
test('คำสั่งเปลี่ยนข้อมูลที่ไม่มี header กัน CSRF ถูกปฏิเสธ', async () => {
  const r = await fetch(base + '/api/logout', { method: 'POST' }); assert.equal(r.status, 403)
})
test('ล็อกอินผิดซ้ำ ๆ ถูกหน่วง (429) และแอดมินคนสุดท้ายลบไม่ได้', async () => {
  for (let i = 0; i < 5; i++) await login('AAA', 'adam', 'wrong-password-1')
  assert.equal((await login('AAA', 'adam')).status, 429)
  const root = (await login('Patineer', 'root')).cookie, me = store.findUser('Patineer', 'root')
  assert.equal((await call('DELETE', '/api/admin/users/' + me.id, { cookie: root })).status, 400)
})
