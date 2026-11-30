// การติดต่อเซิร์ฟเวอร์: ทุกอย่างผ่าน /api (ล็อกอินด้วยคุกกี้ HttpOnly) -- เซิร์ฟเวอร์เป็นผู้ตัดสินสิทธิ์ ไม่ใช่หน้าเว็บ
const base = import.meta.env.BASE_URL
// ปุ่ม "อัปเดตข้อมูล" สั่งสแกน raw/ ได้เฉพาะตอน dev (หรือเปิดด้วย VITE_RESCAN=true ตอน build)
export const CAN_RESCAN = import.meta.env.DEV || import.meta.env.VITE_RESCAN === 'true'

export class ApiError extends Error {
  constructor(status, code, message) { super(message || code || 'error'); this.status = status; this.code = code }
}
let onAuthLost = () => {}
export const setAuthHandler = fn => { onAuthLost = fn }   // เรียกเมื่อเซสชันหมดอายุ (401) หรือถูกบังคับเปลี่ยนรหัส (403 password_change_required)

async function request(method, path, body) {
  let r
  try {
    r = await fetch(`${base}api/${path}`, {
      method, credentials: 'same-origin', cache: 'no-store',
      headers: { ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(method !== 'GET' ? { 'X-Requested-With': 'patineer' } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch { throw new ApiError(0, 'network', 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้') }
  let j = null
  try { j = await r.json() } catch { /* ไม่ใช่ JSON */ }
  if (!r.ok) {
    const e = new ApiError(r.status, j?.error, j?.message)
    if (j) e.data = j
    if (path !== 'login' && path !== 'me' && (r.status === 401 || (r.status === 403 && j?.error === 'password_change_required'))) onAuthLost(e)
    throw e
  }
  if (j === null) throw new ApiError(r.status, 'bad_response', 'เซิร์ฟเวอร์ตอบกลับผิดรูปแบบ (ไม่พบ API?)')
  return j
}
export const api = {
  get: path => request('GET', path),
  post: (path, body = {}) => request('POST', path, body),
  put: (path, body) => request('PUT', path, body),
  patch: (path, body) => request('PATCH', path, body),
  del: path => request('DELETE', path),
}

const enc = encodeURIComponent
export const getManifest = () => api.get('data/manifest.json')              // { updated, companies } -- ลูกค้าได้เฉพาะบริษัทตัวเอง
export const getStatus = () => api.get('data/_status.json').catch(() => null)   // สถานะวงจร (runner.py)
export const getCompany = name => api.get(`data/${enc(name)}.json`)
export const getLo = name => api.get(`data/lo/${enc(name)}.json`).catch(() => null)     // สเปกตรัมละเอียดย่านต่ำ ไม่มี = ไม่เป็นไร
export const getMeta = name => api.get(`data/meta/${enc(name)}.json`).catch(() => null) // ข้อมูลเสริมราย capture ไม่มี = ไม่เป็นไร
export const getPred = name => api.get(`data/pred/${enc(name)}.json`).catch(() => null)      // ผลทำนายของโมเดล (ml/predict.py) ไม่มี = ไม่เป็นไร
export const getLabels = co => api.get(`labels/${enc(co)}`)                                  // { items, classes } -- label ที่ผู้เชี่ยวชาญใส่ (ml/label_api.py)
export const postLabel = (co, body) => api.post(`labels/${enc(co)}`, body)                  // เพิ่ม/แก้ (มี id = แก้) -> { item }
export const deleteLabel = (co, id) => api.del(`labels/${enc(co)}/${enc(id)}`)
export const getCriteria = co => api.get(`criteria/${enc(co)}`)
export const putCriteria = (co, v) => api.put(`criteria/${enc(co)}`, v)
export const rescan = async () => {
  const r = await fetch(`${base}api/rescan`, { method: 'POST', headers: { 'X-Requested-With': 'patineer' } })
  if (!r.ok) throw new Error('rescan failed')
}
