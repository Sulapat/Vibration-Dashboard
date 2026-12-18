// ระดับความรุนแรงของการสั่น (ISO 10816-3): เลือก Class จาก Rated Power + Mounting แล้วเทียบ velocity RMS (mm/s) กับเกณฑ์ที่เลือกอยู่
import { zoneOf } from './criteria'

export const ZONE_COLOR = { A: '#22c55e', B: '#facc15', C: '#f97316', D: '#ef4444' }

/** index ของ Class ในเกณฑ์ที่เลือก (null = ตัดสินไม่ได้)
 *  เกณฑ์ 4 Class (รูปแบบ ISO 10816-3: I–IV): <15 kW → I | 15–300 kW แข็ง → II, อ่อน → III | >300 kW แข็ง → III, อ่อน → IV
 *  เกณฑ์ที่มี Class เดียว → ใช้ Class นั้น  | จำนวนอื่น → ไม่รู้ว่าจับคู่กับเครื่องอย่างไร จึงไม่ตัดสินโซน */
export function classIndex(specs, criteria) {
  const n = criteria?.classes?.length || 0
  if (n === 1) return 0
  if (n !== 4) return null
  const kw = Number(specs?.ratedPower)
  if (!Number.isFinite(kw) || kw <= 0) return null
  if (kw < 15) return 0
  const m = String(specs?.mounting || '')
  const flex = /flex/i.test(m), rigid = /rigid/i.test(m)
  if (!flex && !rigid) return null
  return kw <= 300 ? (rigid ? 1 : 2) : (rigid ? 2 : 3)
}

/** ขอบเขตโซนของเครื่อง [A|B, B|C, C|D] (mm/s) หรือ null */
export function limitsFor(device, criteria) {
  const i = classIndex(device?.specs, criteria)
  return i === null ? null : { cls: criteria.classes[i], lim: criteria.classes[i].lim.map(Number) }
}

/** capture หนึ่งรายการ -> { v (mm/s สูงสุดของ 3 แกน), axis, zone|null, cls|null }  (null = ไม่มีค่า velocity ใน capture นี้) */
export function severity(rec, device, criteria) {
  const vel = rec?.vel
  if (!Array.isArray(vel) || !vel.length) return null
  let axis = 0; vel.forEach((x, i) => { if (x > vel[axis]) axis = i })
  const L = limitsFor(device, criteria)
  return { v: vel[axis], axis, zone: L ? zoneOf(vel[axis], L.lim) : null, cls: L?.cls || null }
}
