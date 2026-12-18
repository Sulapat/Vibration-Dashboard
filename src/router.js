// ตัวสลับหน้าแบบ hash (ไม่ต้องติดตั้ง vue-router):
//   #/                          Dashboard รวมทุกบริษัท (Admin)
//   #/company/<ชื่อบริษัท>        Dashboard รายบริษัท
//   #/analyze?co=<บริษัท>&dv=<รหัสเซนเซอร์>   Vibration Analyze (หน้าวิเคราะห์เดิม)
//   #/users                     จัดการบริษัท/ผู้ใช้ (ทีมแอดมิน)    #/account  เปลี่ยนรหัสผ่านของตัวเอง
import { reactive } from 'vue'

function parse() {
  const h = location.hash.replace(/^#/, '') || '/'
  const [path, qs = ''] = h.split('?')
  const seg = path.split('/').filter(Boolean).map(s => { try { return decodeURIComponent(s) } catch { return s } })
  const query = Object.fromEntries(new URLSearchParams(qs))
  if (seg[0] === 'company' && seg[1]) return { name: 'company', co: seg[1], query }
  if (seg[0] === 'analyze') return { name: 'analyze', co: '', query }
  if (seg[0] === 'users') return { name: 'users', co: '', query }
  if (seg[0] === 'account') return { name: 'account', co: '', query }
  return { name: 'overview', co: '', query }
}

export const route = reactive(parse())
window.addEventListener('hashchange', () => Object.assign(route, parse()))

export const href = {
  overview: () => '#/',
  company: co => '#/company/' + encodeURIComponent(co),
  users: () => '#/users',
  account: () => '#/account',
  analyze: (co, dv) => '#/analyze' + (co ? '?' + new URLSearchParams({ co, ...(dv ? { dv } : {}) }) : ''),
}
export const go = h => { location.hash = h }
