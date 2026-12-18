// ที่เก็บบัญชี: ไฟล์ JSON ไฟล์เดียว (เขียนแบบ atomic) + เกณฑ์ ISO ต่อบริษัท + audit log
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'

const norm = s => String(s || '').trim().toLowerCase()

export function createStore(dir, { platform }) {
  fs.mkdirSync(path.join(dir, 'criteria'), { recursive: true, mode: 0o700 })
  const file = path.join(dir, 'accounts.json')
  let db
  try { db = JSON.parse(fs.readFileSync(file, 'utf8')) } catch { db = null }
  if (!db) db = { secret: crypto.randomBytes(48).toString('base64'), companies: {}, users: [] }
  if (!db.companies[platform]) db.companies[platform] = { name: platform, platform: true, createdAt: new Date().toISOString() }
  const save = () => {
    const tmp = file + '.tmp'
    fs.writeFileSync(tmp, JSON.stringify(db, null, 2), { mode: 0o600 })
    fs.renameSync(tmp, file)
  }
  save()

  const companyByName = n => Object.values(db.companies).find(c => norm(c.name) === norm(n)) || null
  const findUser = (company, username) => {
    const c = companyByName(company); if (!c) return null
    return db.users.find(u => u.company === c.name && norm(u.username) === norm(username)) || null
  }
  const pub = u => u && ({ id: u.id, company: u.company, username: u.username, role: u.role, disabled: !!u.disabled, mustChange: !!u.mustChange, createdAt: u.createdAt, lastLogin: u.lastLogin || null })

  const critFile = co => path.join(dir, 'criteria', encodeURIComponent(co) + '.json')

  return {
    secret: () => process.env.SESSION_SECRET || db.secret,
    platform,
    companies: () => Object.values(db.companies),
    companyByName,
    addCompany(name) { const c = { name, createdAt: new Date().toISOString() }; db.companies[name] = c; save(); return c },
    users: company => db.users.filter(u => !company || u.company === company),
    userById: id => db.users.find(u => u.id === id) || null,
    findUser,
    pub,
    addUser({ company, username, role, hash, mustChange }) {
      const u = { id: crypto.randomUUID(), company, username, role, hash, ver: 1, mustChange: !!mustChange, disabled: false, createdAt: new Date().toISOString() }
      db.users.push(u); save(); return u
    },
    update(u, patch) { Object.assign(u, patch); save(); return u },
    remove(u) { db.users = db.users.filter(x => x !== u); save() },
    activePlatformAdmins: () => db.users.filter(u => u.role === 'platform_admin' && !u.disabled),

    getCriteria(co) { try { return JSON.parse(fs.readFileSync(critFile(co), 'utf8')) } catch { return null } },
    putCriteria(co, v) { const f = critFile(co); fs.writeFileSync(f + '.tmp', JSON.stringify(v), { mode: 0o600 }); fs.renameSync(f + '.tmp', f) },

    audit(ev, who, detail = {}) {
      const line = JSON.stringify({ t: new Date().toISOString(), ev, user: who?.username, company: who?.company, ...detail })
      try { fs.appendFileSync(path.join(dir, 'audit.log'), line + '\n', { mode: 0o600 }) } catch { /* ไม่ให้ระบบล้มเพราะ log */ }
    },
  }
}
