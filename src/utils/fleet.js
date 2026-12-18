// ภาพรวมทุกเซนเซอร์: capture ล่าสุดของแต่ละเซนเซอร์ + โซน ISO + แนวโน้ม + ไม่ส่งข้อมูลมากี่วัน
import { limitsFor } from './severity'
import { zoneOf } from './criteria'
import { key } from './format'
import { acc } from './units'

export const DAY = 864e5
export const TREND_DAYS = 7      // เทียบค่าเฉลี่ย 7 วันล่าสุด กับ 7 วันก่อนหน้า (นับจาก capture ล่าสุดของเซนเซอร์นั้น)
export const TREND_PCT = 0.15    // เปลี่ยนเกิน ±15% ถึงแสดงลูกศรขึ้น/ลง
export const ZONE_RANK = { A: 1, B: 2, C: 3, D: 4 }

export const mean = a => a.reduce((s, x) => s + x, 0) / a.length
const maxOf = a => (Array.isArray(a) && a.length ? Math.max(...a) : null)

/** ความรุนแรงของ capture หนึ่งรายการ: ใช้ velocity (mm/s) ถ้ามี ไม่มีใช้ความเร่ง RMS สูงสุด */
export const level = r => (Array.isArray(r.vel) && r.vel.length ? maxOf(r.vel) : acc(maxOf(r.rms) ?? 0))

function trendOf(rs, tLast) {      // rs เรียงเวลาแล้ว
  const w = TREND_DAYS * DAY
  const a = rs.filter(r => Date.parse(r.t) > tLast - w).map(level)
  const b = rs.filter(r => { const t = Date.parse(r.t); return t <= tLast - w && t > tLast - 2 * w }).map(level)
  if (a.length < 3 || b.length < 3) return null
  const m0 = mean(b); if (!(m0 > 0)) return null
  const pct = (mean(a) - m0) / m0
  return { pct, dir: pct > TREND_PCT ? 'up' : pct < -TREND_PCT ? 'down' : 'flat' }
}

/** แถวของตารางภาพรวม ; data = { companies, cache, metas } (reactive จาก useDashboard) */
export function buildFleet({ companies, cache, metas }, criteria, now = Date.now()) {
  const out = []
  for (const c of companies || []) {
    const recs = cache[c.name]; if (!recs) continue
    const by = {}; recs.forEach(r => (by[r.dv] = by[r.dv] || []).push(r))
    const devs = Object.fromEntries((c.devices || []).map(d => [d.dv, d]))
    for (const dv of new Set([...Object.keys(by), ...Object.keys(devs)])) {
      const dev = devs[dv] || null, rs = (by[dv] || []).slice().sort((a, b) => (a.t < b.t ? -1 : 1))
      const last = rs[rs.length - 1] || null
      const L = limitsFor(dev, criteria), vel = last && Array.isArray(last.vel) && last.vel.length ? last.vel : null
      const tLast = last ? Date.parse(last.t) : null
      const ls = Date.parse(dev?.live?.lastSeen || '')                          // เวลาที่ Vib-Guard บอกว่าเซนเซอร์ส่งข้อมูลล่าสุด (lastedSendAt) ถ้ามี ใช้ตัวที่ใหม่กว่า
      const tSeen = Math.max(tLast ?? -Infinity, Number.isFinite(ls) ? ls : -Infinity)
      const days = Number.isFinite(tSeen) ? Math.max(0, (now - tSeen) / DAY) : null
      const every = Number(dev?.config?.interval) > 0 ? dev.config.interval / 86400 : 0
      const staleAt = Math.max(1, 3 * every)                                    // เกิน 3 เท่าของรอบวัด (อย่างน้อย 1 วัน) = เงียบผิดปกติ
      const stale = days === null ? 2 : days > 3 * staleAt ? 2 : days > staleAt ? 1 : 0
      const v = vel ? maxOf(vel) : null
      const zone = v !== null && L ? zoneOf(v, L.lim) : null
      const tmp = last ? (metas[c.name] || {})[key(last)]?.temperature : null
      const concern = Math.max(zone ? ZONE_RANK[zone] * 10 : 5, stale === 2 ? 25 : stale === 1 ? 15 : 0)   // D > C > เงียบนาน > B > เงียบ > A
      out.push({
        id: c.name + '|' + dv, co: c.name, dv, dev, last, count: rs.length,
        machine: dev?.machine || '', motor: dev?.motor || '', position: dev?.position || '',
        vel, v, zone, zones: vel && L ? vel.map(x => zoneOf(x, L.lim)) : null, cls: L?.cls || null,
        acc: last ? acc(maxOf(last.rms) ?? 0) : null,
        kurt: last ? maxOf(last.kurt) : null,
        temp: typeof tmp === 'number' ? tmp : (typeof dev?.telemetry?.temperature === 'number' ? dev.telemetry.temperature : null),
        days, stale, trend: last ? trendOf(rs, tLast) : null, concern,
      })
    }
  }
  return out
}

export const nameOf = r => [r.machine, [r.motor, r.position].filter(Boolean).join(' ')].filter(Boolean).join(' / ')

export function daysText(d) {
  if (d === null) return 'ไม่เคยส่ง'
  if (d < 1 / 24) return '< 1 ชม.'
  if (d < 1) return Math.floor(d * 24) + ' ชม.'
  return Math.floor(d) + ' วัน'
}
