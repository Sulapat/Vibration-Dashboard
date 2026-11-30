// เซสชันผู้ใช้ (singleton): ใครล็อกอินอยู่ มีสิทธิ์อะไร -- ข้อมูลมาจาก /api/me ที่เซิร์ฟเวอร์ตัดสินให้
// หมายเหตุ: can() ใช้ซ่อน/แสดงปุ่มเท่านั้น ความปลอดภัยจริงอยู่ที่เซิร์ฟเวอร์ (ตรวจทุกคำขอ)
import { reactive } from 'vue'
import { api, setAuthHandler } from '../api'

export const ROLE_LABEL = { platform_admin: 'ทีมแอดมิน', company_admin: 'ผู้ดูแลบริษัท', viewer: 'ผู้ชม' }
const LAST_CO = 'pt.lastCompany'

const s = reactive({ status: 'loading', error: '', user: null, permissions: [], platform: false, mustChange: false })
const apply = me => {
  s.user = me.user; s.permissions = me.permissions || []; s.platform = !!me.platform; s.mustChange = !!me.mustChange
  s.status = 'ready'; s.error = ''
}
const clear = () => { s.user = null; s.permissions = []; s.platform = false; s.mustChange = false }

setAuthHandler(e => {
  if (e.status === 401) { if (s.user) { clear(); location.reload() } }   // หมดอายุ/ถูกปิดบัญชี: ล้างข้อมูลในหน้าทั้งหมดแล้วกลับไปหน้าล็อกอิน
  else s.mustChange = true
})

export async function loadSession() {
  s.status = 'loading'
  try { apply(await api.get('me')) }
  catch (e) {
    clear()
    if (e.status === 401) { s.status = 'anon'; s.error = '' }
    else { s.status = 'error'; s.error = e.status === 0 || e.code === 'bad_response' || e.status === 404 ? 'ติดต่อเซิร์ฟเวอร์ API ไม่ได้ — ตรวจว่าเซิร์ฟเวอร์ (server/index.mjs) กำลังรันอยู่' : (e.message || 'เกิดข้อผิดพลาด') }
  }
}
export async function login(company, username, password) {
  const me = await api.post('login', { company: company.trim(), username: username.trim(), password })
  try { localStorage.setItem(LAST_CO, company.trim()) } catch { /* ไม่เป็นไร */ }
  apply(me)
}
export async function logout() {
  try { await api.post('logout') } catch { /* ออกจากหน้าอยู่ดี */ }
  clear(); location.hash = '#/'; location.reload()   // ล้างข้อมูลที่ค้างในหน่วยความจำทั้งหมด
}
export async function changePassword(current, next) { apply(await api.post('me/password', { current, next })) }
export const lastCompany = () => { try { return localStorage.getItem(LAST_CO) || '' } catch { return '' } }

export const homeHref = () => (s.user && !s.platform ? '#/company/' + encodeURIComponent(s.user.company) : '#/')
export const can = perm => s.permissions.includes(perm)
export function useSession() { return s }
