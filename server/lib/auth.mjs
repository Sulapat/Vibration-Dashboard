// รหัสผ่าน (scrypt), โทเค็นเซสชัน (HMAC), และตารางสิทธิของแต่ละ role
import crypto from 'node:crypto'
import { promisify } from 'node:util'

const scrypt = promisify(crypto.scrypt)
const N = 16384

// ---- role -> permission ----------------------------------------------------------------
// เพิ่ม/ปรับสิทธิที่นี่ที่เดียว (เว็บรับรายการ permission ของผู้ใช้จาก /api/me ไปใช้ซ่อน/แสดงปุ่ม)
export const PERMS = {
  platform_admin: ['company.any', 'dashboard.view', 'analyze.view', 'criteria.edit', 'users.manage'],
  company_admin: ['dashboard.view', 'analyze.view', 'criteria.edit'],   // ยังไม่ให้ลูกค้าจัดการผู้ใช้เอง (ทีมแอดมินสร้างให้) -- เปิดภายหลังด้วยการเพิ่ม 'users.manage' ที่นี่
  viewer: ['dashboard.view', 'analyze.view'],
}
export const ROLE_LABEL = { platform_admin: 'ทีมแอดมิน', company_admin: 'ผู้ดูแลบริษัท', viewer: 'ผู้ชม' }
export const can = (user, perm) => !!user && (PERMS[user.role] || []).includes(perm)

// ---- รหัสผ่าน ---------------------------------------------------------------------------
export async function hashPassword(pw) {
  const salt = crypto.randomBytes(16)
  const h = await scrypt(pw, salt, 64, { N })
  return `scrypt$${salt.toString('base64')}$${h.toString('base64')}`
}
export async function verifyPassword(pw, stored) {
  const [alg, s, h] = String(stored).split('$')
  if (alg !== 'scrypt' || !s || !h) return false
  const want = Buffer.from(h, 'base64')
  const got = await scrypt(String(pw), Buffer.from(s, 'base64'), want.length, { N })
  return crypto.timingSafeEqual(got, want)
}
// ใช้เทียบเวลาให้เท่ากันเมื่อไม่พบผู้ใช้ (กันเดา username จากความเร็วตอบ)
export const DUMMY_HASH = await hashPassword(crypto.randomBytes(8).toString('hex'))

export const checkPasswordPolicy = pw =>
  typeof pw !== 'string' || pw.length < 10 ? 'รหัสผ่านต้องยาวอย่างน้อย 10 ตัวอักษร'
    : pw.length > 200 ? 'รหัสผ่านยาวเกินไป'
    : /^(.)\1+$/.test(pw) ? 'รหัสผ่านง่ายเกินไป' : ''
const ALPHA = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
export const genPassword = (n = 16) => Array.from(crypto.randomBytes(n), b => ALPHA[b % ALPHA.length]).join('')

// ---- โทเค็นเซสชัน: base64url(payload).base64url(hmac) -------------------------------------
const b64 = b => Buffer.from(b).toString('base64url')
export function signToken(secret, payload) {
  const body = b64(JSON.stringify(payload))
  return body + '.' + crypto.createHmac('sha256', secret).update(body).digest('base64url')
}
export function readToken(secret, token) {
  const [body, sig] = String(token || '').split('.')
  if (!body || !sig) return null
  const want = crypto.createHmac('sha256', secret).update(body).digest()
  const got = Buffer.from(sig, 'base64url')
  if (got.length !== want.length || !crypto.timingSafeEqual(got, want)) return null
  try { return JSON.parse(Buffer.from(body, 'base64url').toString()) } catch { return null }
}
