// เซิร์ฟเวอร์เดียวทำสามอย่าง: (1) ล็อกอิน/เซสชัน  (2) เสิร์ฟข้อมูลเฉพาะบริษัทที่ผู้ใช้มีสิทธิ  (3) เสิร์ฟหน้าเว็บ (dist)
// ไม่มี dependency ภายนอก (Node 18+)
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import { createStore } from './lib/store.mjs'
import { createLabels } from './labels.mjs'
import { PERMS, ROLE_LABEL, can, hashPassword, verifyPassword, DUMMY_HASH, checkPasswordPolicy, genPassword, signToken, readToken } from './lib/auth.mjs'

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.woff': 'font/woff', '.map': 'application/json' }
const norm = s => String(s || '').trim().toLowerCase()
const str = (v, max = 200) => (typeof v === 'string' && v.length <= max ? v : null)
const USERNAME = /^[A-Za-z0-9._@-]{3,64}$/
const COOKIE = 'pt_session'
const FAIL_WINDOW = 15 * 60_000, FAIL_MAX_ACCOUNT = 5, FAIL_MAX_IP = 40

export function createApp(cfg) {
  const { dataDir, accountsDir, distDir, platform = 'Patineer', secureCookie = true, trustProxy = false, sessionHours = 12 } = cfg
  const store = createStore(accountsDir, { platform })
  // label ผู้เชี่ยวชาญ (ml/label_api.py ผ่าน ml/label_cli.py) : เปิดเมื่อมี Python (serve.mjs ตั้ง VG_LABEL_PY ให้) ไม่มี = /api/labels ตอบ 404 เหมือนเดิม
  const labels = cfg.labels || createLabels({ python: process.env.VG_LABEL_PY || '', root: process.env.VG_ROOT || process.cwd(), dataDir })
  const SESSION_MS = sessionHours * 3600_000

  // ป้องกันพลาด: ถ้าไฟล์ข้อมูลหลุดไปอยู่ใน dist (Vite คัดลอก public/ ไปให้) ใครก็ดาวน์โหลดได้โดยไม่ล็อกอิน
  if (distDir && fs.existsSync(path.join(distDir, 'data', 'manifest.json')) && !cfg.allowPublicData)
    throw new Error(`พบ ${path.join(distDir, 'data')} ใน dist -- ข้อมูลทุกบริษัทจะเปิดสาธารณะ ลบโฟลเดอร์ data ออกจาก dist (ดู README)`)

  // ---- ตัวช่วย ------------------------------------------------------------------------------
  const ipOf = req => (trustProxy && String(req.headers['x-forwarded-for'] || '').split(',')[0].trim()) || req.socket.remoteAddress || '?'
  const send = (res, status, obj, headers = {}) => {
    const body = JSON.stringify(obj)
    res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers })
    res.end(body)
  }
  const fail = (res, status, error, extra = {}) => send(res, status, { error, ...extra })
  const readBody = (req, limit = 512 * 1024) => new Promise((resolve, reject) => {
    let n = 0; const chunks = []
    req.on('data', c => { n += c.length; if (n > limit) { reject(Object.assign(new Error('too_large'), { status: 413 })); req.destroy() } else chunks.push(c) })
    req.on('end', () => { try { resolve(chunks.length ? JSON.parse(Buffer.concat(chunks).toString()) : {}) } catch { reject(Object.assign(new Error('bad_json'), { status: 400 })) } })
    req.on('error', reject)
  })
  const cookieOf = (req, name) => (String(req.headers.cookie || '').split(/;\s*/).map(s => s.split('=')).find(([k]) => k === name) || [])[1]
  const setCookie = (user, exp) => {
    const tok = signToken(store.secret(), { u: user.id, v: user.ver, exp })
    return `${COOKIE}=${tok}; HttpOnly; SameSite=Strict; Path=/; Max-Age=${Math.floor((exp - Date.now()) / 1000)}${secureCookie ? '; Secure' : ''}`
  }
  const clearCookie = `${COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0${secureCookie ? '; Secure' : ''}`
  const sessionUser = req => {
    const p = readToken(store.secret(), cookieOf(req, COOKIE))
    if (!p || !(p.exp > Date.now())) return null
    const u = store.userById(p.u)
    return u && !u.disabled && u.ver === p.v ? { user: u, exp: p.exp } : null   // เปลี่ยนรหัส/ปิดบัญชี/ลดสิทธิ -> ver เปลี่ยน -> เซสชันเก่าใช้ไม่ได้ทันที
  }
  const meOf = u => ({ user: store.pub(u), permissions: PERMS[u.role] || [], platform: can(u, 'company.any'), mustChange: !!u.mustChange })
  const canSee = (u, co) => can(u, 'company.any') || u.company === co

  // ---- จำกัดจำนวนครั้งที่ล็อกอินผิด (ในหน่วยความจำ) --------------------------------------------
  const fails = new Map()
  const hit = (k) => { const now = Date.now(); const a = (fails.get(k) || []).filter(t => now - t < FAIL_WINDOW); return a }
  const locked = (k, max) => { const a = hit(k); return a.length >= max ? Math.ceil((FAIL_WINDOW - (Date.now() - a[0])) / 1000) : 0 }
  const addFail = k => { const a = hit(k); a.push(Date.now()); fails.set(k, a) }
  setInterval(() => { for (const k of fails.keys()) if (!hit(k).length) fails.delete(k) }, 5 * 60_000).unref()

  // ---- ข้อมูลของบริษัท ----------------------------------------------------------------------
  const readJson = f => JSON.parse(fs.readFileSync(f, 'utf8'))
  const safeName = n => typeof n === 'string' && n.length > 0 && n.length < 200 && !/[\\/\0]/.test(n) && !n.startsWith('.')

  function serveData(req, res, u, rest) {
    if (u.mustChange) return fail(res, 403, 'password_change_required')
    if (!can(u, 'dashboard.view')) return fail(res, 403, 'forbidden')
    const all = can(u, 'company.any')
    let m
    try {
      if (rest === 'manifest.json') {
        const mf = readJson(path.join(dataDir, 'manifest.json'))
        if (all) return send(res, 200, mf)
        return send(res, 200, { updated: mf.updated, companies: (mf.companies || []).filter(c => c.name === u.company) })   // บอกเฉพาะบริษัทตัวเอง และไม่ส่งฟิลด์อื่นที่อาจรวมข้อมูลข้ามบริษัท
      }
      if (rest === '_status.json') {
        const st = readJson(path.join(dataDir, '_status.json'))
        if (all) return send(res, 200, st)
        return send(res, 200, { ok: st.ok !== false && !st.stale, lastOk: st.lastOk, intervalMinutes: st.intervalMinutes, steps: {} })   // ลูกค้าไม่เห็นรายละเอียดขั้นตอน/ชื่อบริษัทอื่น
      }
      const mm = /^(?:(lo|meta|pred)\/)?(.+)\.json$/.exec(rest)   // pred = ผลทำนายของโมเดล (ml/predict.py) กฎสิทธิ์เหมือน meta/lo: เห็นเฉพาะบริษัทตัวเอง
      if (!mm) return fail(res, 404, 'not_found')
      let name; try { name = decodeURIComponent(mm[2]) } catch { return fail(res, 400, 'bad_request') }
      if (!safeName(name)) return fail(res, 404, 'not_found')
      if (!canSee(u, name)) return fail(res, 403, 'forbidden')
      const f = path.join(dataDir, mm[1] || '', name + '.json')
      if (!f.startsWith(path.resolve(dataDir) + path.sep) || !fs.existsSync(f)) return fail(res, 404, 'not_found')
      res.writeHead(200, { 'Content-Type': MIME['.json'], 'Cache-Control': 'private, no-store' })
      fs.createReadStream(f).pipe(res)
    } catch { fail(res, 404, 'not_found') }
  }

  // ---- การจัดการผู้ใช้ ----------------------------------------------------------------------
  const rolesFor = company => (company === platform ? ['platform_admin'] : ['company_admin', 'viewer'])
  // actor จัดการ target ได้ไหม (ต้องมีสิทธิ users.manage และอยู่ในขอบเขตบริษัท)
  const manageable = (actor, company) => can(actor, 'users.manage') && (can(actor, 'company.any') || actor.company === company)
  const wouldLoseLastAdmin = target => target.role === 'platform_admin' && !target.disabled && store.activePlatformAdmins().length <= 1

  async function admin(req, res, actor, url, body) {
    const p = url.pathname, method = req.method
    if (!can(actor, 'users.manage')) return fail(res, 403, 'forbidden')

    if (p === '/api/admin/companies' && method === 'GET') {
      const mine = store.companies().filter(c => can(actor, 'company.any') || c.name === actor.company)
      let available = []
      if (can(actor, 'company.any')) { try { const have = new Set(store.companies().map(c => norm(c.name))); available = readJson(path.join(dataDir, 'manifest.json')).companies.map(c => c.name).filter(n => !have.has(norm(n))) } catch { /* ยังไม่มี manifest */ } }
      return send(res, 200, { companies: mine.map(c => ({ name: c.name, platform: !!c.platform, users: store.users(c.name).length })), available })
    }
    if (p === '/api/admin/companies' && method === 'POST') {
      if (!can(actor, 'company.any')) return fail(res, 403, 'forbidden')
      const name = str(body.name, 80)?.trim()
      if (!name || !safeName(name)) return fail(res, 400, 'invalid_company', { message: 'ชื่อบริษัทไม่ถูกต้อง' })
      if (store.companyByName(name)) return fail(res, 409, 'exists', { message: 'มีบริษัทนี้แล้ว' })
      let inManifest = false
      try { inManifest = readJson(path.join(dataDir, 'manifest.json')).companies.some(c => c.name === name) } catch { /* ไม่เป็นไร */ }
      const c = store.addCompany(name); store.audit('company.add', actor, { target: name })
      return send(res, 201, { company: { name: c.name, users: 0 }, inManifest })
    }
    if (p === '/api/admin/users' && method === 'GET') {
      const co = url.searchParams.get('company') || actor.company
      if (!manageable(actor, co)) return fail(res, 403, 'forbidden')
      return send(res, 200, { users: store.users(store.companyByName(co)?.name || co).map(store.pub) })
    }
    if (p === '/api/admin/users' && method === 'POST') {
      const co = store.companyByName(str(body.company))
      if (!co || !manageable(actor, co.name)) return fail(res, 403, 'forbidden')
      const username = str(body.username, 64)?.trim(), role = body.role
      if (!username || !USERNAME.test(username)) return fail(res, 400, 'invalid_username', { message: 'username ใช้ A-Z a-z 0-9 . _ @ - ยาว 3-64 ตัว' })
      if (!rolesFor(co.name).includes(role)) return fail(res, 400, 'invalid_role', { message: 'role ไม่ถูกต้อง' })
      if (store.findUser(co.name, username)) return fail(res, 409, 'exists', { message: 'มี username นี้ในบริษัทแล้ว' })
      const given = body.password != null
      const pw = given ? body.password : genPassword()
      const bad = checkPasswordPolicy(pw); if (bad) return fail(res, 400, 'weak_password', { message: bad })
      const u = store.addUser({ company: co.name, username, role, hash: await hashPassword(pw), mustChange: true })
      store.audit('user.add', actor, { target: `${co.name}/${username}`, role })
      return send(res, 201, { user: store.pub(u), ...(given ? {} : { initialPassword: pw }) })
    }
    const mu = /^\/api\/admin\/users\/([\w-]+)$/.exec(p)
    if (mu) {
      const t = store.userById(mu[1])
      if (!t || !manageable(actor, t.company)) return fail(res, 404, 'not_found')
      const self = t.id === actor.id
      if (method === 'DELETE') {
        if (self) return fail(res, 400, 'self', { message: 'ลบบัญชีตัวเองไม่ได้' })
        if (wouldLoseLastAdmin(t)) return fail(res, 400, 'last_admin', { message: 'ต้องเหลือแอดมินอย่างน้อย 1 คน' })
        store.remove(t); store.audit('user.delete', actor, { target: `${t.company}/${t.username}` })
        return send(res, 200, { ok: true })
      }
      if (method === 'PATCH') {
        const patch = {}; let note = {}
        if (body.role !== undefined) {
          if (!rolesFor(t.company).includes(body.role)) return fail(res, 400, 'invalid_role', { message: 'role ไม่ถูกต้อง' })
          if (self) return fail(res, 400, 'self', { message: 'เปลี่ยน role ตัวเองไม่ได้' })
          patch.role = body.role
        }
        if (body.disabled !== undefined) {
          if (self && body.disabled) return fail(res, 400, 'self', { message: 'ปิดบัญชีตัวเองไม่ได้' })
          if (body.disabled && wouldLoseLastAdmin(t)) return fail(res, 400, 'last_admin', { message: 'ต้องเหลือแอดมินอย่างน้อย 1 คน' })
          patch.disabled = !!body.disabled
        }
        if (body.resetPassword || body.password !== undefined) {
          const pw = body.password !== undefined ? body.password : genPassword()
          const bad = checkPasswordPolicy(pw); if (bad) return fail(res, 400, 'weak_password', { message: bad })
          patch.hash = await hashPassword(pw); patch.mustChange = true
          if (body.password === undefined) note = { initialPassword: pw }
        }
        if (!Object.keys(patch).length) return fail(res, 400, 'nothing')
        if (patch.role && wouldLoseLastAdmin(t) && patch.role !== 'platform_admin') return fail(res, 400, 'last_admin', { message: 'ต้องเหลือแอดมินอย่างน้อย 1 คน' })
        patch.ver = t.ver + 1   // เซสชันเดิมของคนนี้หมดอายุทันที
        store.update(t, patch)
        store.audit('user.update', actor, { target: `${t.company}/${t.username}`, fields: Object.keys(patch).filter(k => k !== 'hash' && k !== 'ver') })
        return send(res, 200, { user: store.pub(t), ...note })
      }
    }
    fail(res, 404, 'not_found')
  }

  // ---- routing หลัก -------------------------------------------------------------------------
  async function api(req, res, url) {
    const p = url.pathname, method = req.method
    // กัน CSRF: คำสั่งที่เปลี่ยนข้อมูลต้องมี header พิเศษ (ฟอร์มข้ามเว็บใส่เองไม่ได้) + Origin ต้องตรง (ถ้ามี)
    if (method !== 'GET' && method !== 'HEAD') {
      if (req.headers['x-requested-with'] !== 'patineer') return fail(res, 403, 'csrf')
      const o = req.headers.origin; if (o) { try { if (new URL(o).host !== req.headers.host) return fail(res, 403, 'csrf') } catch { return fail(res, 403, 'csrf') } }
    }
    let body = {}
    if (method === 'POST' || method === 'PUT' || method === 'PATCH') body = await readBody(req)

    if (p === '/api/login' && method === 'POST') {
      const company = str(body.company, 120), username = str(body.username, 80), password = str(body.password, 200)
      const ip = ipOf(req)
      if (!company || !username || !password) return fail(res, 400, 'missing', { message: 'กรอกชื่อบริษัท username และรหัสผ่านให้ครบ' })
      const ka = `a|${ip}|${norm(company)}|${norm(username)}`, ki = `i|${ip}`
      const wait = Math.max(locked(ka, FAIL_MAX_ACCOUNT), locked(ki, FAIL_MAX_IP))
      if (wait) return fail(res, 429, 'too_many_attempts', { retryAfter: wait, message: `ลองผิดหลายครั้งเกินไป รอ ${Math.ceil(wait / 60)} นาทีแล้วลองใหม่` })
      const u = store.findUser(company, username)
      const ok = await verifyPassword(password, u ? u.hash : DUMMY_HASH)
      if (!u || !ok || u.disabled) {
        addFail(ka); addFail(ki); store.audit('login.fail', { username: String(username).slice(0, 80), company: String(company).slice(0, 120) }, { ip })
        return fail(res, 401, 'invalid_credentials', { message: 'ชื่อบริษัท username หรือรหัสผ่านไม่ถูกต้อง' })   // ข้อความเดียวกันทุกกรณี ไม่บอกว่าผิดช่องไหน
      }
      fails.delete(ka)
      store.update(u, { lastLogin: new Date().toISOString() }); store.audit('login.ok', u, { ip })
      return send(res, 200, meOf(u), { 'Set-Cookie': setCookie(u, Date.now() + SESSION_MS) })
    }
    if (p === '/api/logout' && method === 'POST') return send(res, 200, { ok: true }, { 'Set-Cookie': clearCookie })

    const s = sessionUser(req)
    if (!s) return fail(res, 401, 'unauthenticated')
    const u = s.user

    if (p === '/api/me' && method === 'GET') {
      const h = s.exp - Date.now() < SESSION_MS / 2 ? { 'Set-Cookie': setCookie(u, Date.now() + SESSION_MS) } : {}   // ใช้งานอยู่ -> ต่ออายุ
      return send(res, 200, meOf(u), h)
    }
    if (p === '/api/me/password' && method === 'POST') {
      const cur = str(body.current), next = str(body.next)
      if (!cur || !next || !(await verifyPassword(cur, u.hash))) return fail(res, 400, 'wrong_password', { message: 'รหัสผ่านปัจจุบันไม่ถูกต้อง' })
      const bad = checkPasswordPolicy(next); if (bad) return fail(res, 400, 'weak_password', { message: bad })
      if (next === cur) return fail(res, 400, 'same_password', { message: 'รหัสผ่านใหม่ต้องต่างจากเดิม' })
      store.update(u, { hash: await hashPassword(next), mustChange: false, ver: u.ver + 1 }); store.audit('password.change', u)
      return send(res, 200, meOf(u), { 'Set-Cookie': setCookie(u, Date.now() + SESSION_MS) })
    }
    if (u.mustChange) return fail(res, 403, 'password_change_required')

    if (p.startsWith('/api/data/') && method === 'GET') return serveData(req, res, u, p.slice('/api/data/'.length))
    if (p.startsWith('/api/admin/')) return admin(req, res, u, url, body)

    // label ผู้เชี่ยวชาญ: GET /api/labels/<co> · POST /api/labels/<co> · DELETE /api/labels/<co>/<id>  (สิทธิ์: เห็นเฉพาะบริษัทตัวเอง ; เขียนได้เมื่อมี labels.edit หรือเป็นทีมแพลตฟอร์ม)
    const ml = /^\/api\/labels\/(.+)$/.exec(p)
    if (ml && labels.enabled) {
      let parts; try { parts = ['labels', ...ml[1].split('/').map(decodeURIComponent)] } catch { return fail(res, 400, 'bad_request') }
      if (parts.length < 2 || parts.length > 3 || !parts.slice(1).every(safeName)) return fail(res, 400, 'bad_request')
      if (!canSee(u, parts[1]) || !can(u, 'dashboard.view')) return fail(res, 403, 'forbidden')
      if (!['GET', 'POST', 'DELETE'].includes(method)) return fail(res, 405, 'method_not_allowed')
      const canLabel = can(u, 'labels.edit') || can(u, 'company.any')
      if (method !== 'GET' && !canLabel) return fail(res, 403, 'forbidden', { message: 'บัญชีนี้ไม่มีสิทธิ์ใส่ label' })
      const r = await labels.handle(method, parts, method === 'POST' ? body : {}, { name: u.username, company: u.company, platform: can(u, 'company.any'), can_label: canLabel })
      if (method !== 'GET' && r.status === 200) store.audit(method === 'POST' ? 'label.save' : 'label.delete', u, { target: parts[1] })
      return send(res, r.status, r.body)
    }

    const mc = /^\/api\/criteria\/(.+)$/.exec(p)
    if (mc) {
      let co; try { co = decodeURIComponent(mc[1]) } catch { return fail(res, 400, 'bad_request') }
      if (!safeName(co) || !canSee(u, co) || !can(u, 'dashboard.view')) return fail(res, 403, 'forbidden')
      if (method === 'GET') return send(res, 200, store.getCriteria(co) || { items: null, activeId: null })
      if (method === 'PUT') {
        if (!can(u, 'criteria.edit')) return fail(res, 403, 'forbidden')
        const items = body.items
        if (!Array.isArray(items) || items.length > 50 || !items.every(c => c && typeof c === 'object' && typeof c.id === 'string' && typeof c.title === 'string' && Array.isArray(c.classes)))
          return fail(res, 400, 'invalid_criteria')
        store.putCriteria(co, { items, activeId: typeof body.activeId === 'string' ? body.activeId : null, updatedBy: u.username, updatedAt: new Date().toISOString() })
        store.audit('criteria.update', u, { target: co })
        return send(res, 200, { ok: true })
      }
    }
    fail(res, 404, 'not_found')
  }

  // ---- ไฟล์หน้าเว็บ -------------------------------------------------------------------------
  const HEADERS = {
    'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'same-origin',
    'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
  }
  function serveStatic(req, res, url) {
    if (!distDir) return fail(res, 404, 'not_found')
    let rel; try { rel = decodeURIComponent(url.pathname) } catch { return fail(res, 400, 'bad_request') }
    if (/^\/data(\/|$)/.test(rel) || rel.includes('\0')) return fail(res, 404, 'not_found')   // ข้อมูลต้องผ่าน /api/data เท่านั้น
    let f = path.join(distDir, rel)
    if (!f.startsWith(path.resolve(distDir))) return fail(res, 404, 'not_found')
    if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(distDir, 'index.html')   // SPA fallback
    if (!fs.existsSync(f)) return fail(res, 404, 'not_found')
    const cache = /\/assets\//.test(f) ? 'public, max-age=31536000, immutable' : 'no-cache'
    res.writeHead(200, { ...HEADERS, 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream', 'Cache-Control': cache })
    if (req.method === 'HEAD') return res.end()
    fs.createReadStream(f).pipe(res)
  }

  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, 'http://x')
      if (url.pathname.startsWith('/api/')) {
        for (const [k, v] of Object.entries(HEADERS)) res.setHeader(k, v)
        return await api(req, res, url)
      }
      serveStatic(req, res, url)
    } catch (e) {
      if (!res.headersSent) fail(res, e.status || 500, e.status ? e.message : 'server_error')
      else res.end()
      if (!e.status) console.error(e)
    }
  })
  return { server, store }
}
