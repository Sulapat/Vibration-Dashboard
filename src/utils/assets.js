// ภาพรวมระดับ "เครื่องจักร (Asset)" ของแต่ละบริษัท -- ใช้ทั้งหน้า Admin (การ์ดต่อบริษัท) และ Dashboard รายบริษัท
// ใช้ข้อมูลเดียวกับหน้าเดิม (buildFleet = capture ล่าสุดต่อเซนเซอร์) แล้วรวมเป็นรายเครื่องตาม config/sensors.json
// โครงสร้าง 3 ระดับ: เครื่องจักร (machine) → อุปกรณ์/มอเตอร์ (unit) → เซนเซอร์ (sensor)
import { buildFleet, DAY, TREND_PCT, ZONE_RANK, level, mean } from './fleet'
import { severity } from './severity'
import { acc } from './units'

export const BASE_DAYS = 30                                  // "vs 30d" = ค่าล่าสุด เทียบค่าเฉลี่ย 30 วันก่อนหน้าของเซนเซอร์เดียวกัน
export const ZONE_SCORE = { A: 100, B: 75, C: 40, D: 10 }   // คะแนนสุขภาพต่อเครื่อง (ตามโซนที่แย่ที่สุดของเซนเซอร์ในเครื่อง)
export const gradeOf = s => (s >= 90 ? 'A' : s >= 70 ? 'B' : s >= 40 ? 'C' : 'D')
const MODEL_RANK = { OFFLINE: 0, NORMAL: 1, WATCH: 2, ANOMALY: 3 }

export const peak = a => (Array.isArray(a) && a.length ? Math.max(...a) : null)
export const num = v => (v === null || v === undefined ? '—' : v >= 100 ? v.toFixed(0) : v.toFixed(2))
export const pctText = p => (p === null || p === undefined ? '—' : `${p > TREND_PCT ? '▲' : p < -TREND_PCT ? '▼' : '►'} ${p > 0 ? '+' : ''}${Math.round(p * 100)}%`)
export const pctClass = p => (p === null || p === undefined ? 'na' : p >= 0.5 ? 'hi' : p >= TREND_PCT ? 'md' : p <= -TREND_PCT ? 'dn' : 'flat')

/** ค่าล่าสุดเทียบค่าเฉลี่ย 30 วันก่อนหน้า (เศษส่วน เช่น 0.81 = +81%) ; ข้อมูลไม่พอ (<3 capture ก่อนหน้า) = null */
function vs30(rs) {
  if (rs.length < 4) return null
  const last = rs[rs.length - 1], tl = Date.parse(last.t)
  const prev = rs.slice(0, -1).filter(r => Date.parse(r.t) > tl - BASE_DAYS * DAY).map(level)
  if (prev.length < 3) return null
  const m0 = mean(prev)
  return m0 > 0 ? (level(last) - m0) / m0 : null
}

/** สถานะ ML จาก Vib-Guard (Sensors.lastMlStatus) -> NORMAL / WATCH / ANOMALY ; ค่าที่ไม่รู้จัก/ไม่มี = null (ใช้กฎสำรองใน modelOf) */
export function mlStatus(v) {
  const s = String(v ?? '').trim().toUpperCase()
  if (!s) return null
  if (/ANOMAL|ABNORMAL|ALARM|FAULT|CRIT|DANGER/.test(s)) return 'ANOMALY'
  if (/WARN|WATCH|CAUTION|ALERT/.test(s)) return 'WATCH'
  if (/NORMAL|^OK$|GOOD|HEALTHY/.test(s)) return 'NORMAL'
  return null
}

/** "Model": ใช้สถานะ ML จริงของ Vib-Guard (ml) ถ้ามี ; ไม่มี -> สรุปเองจากโซน ISO + การเปลี่ยนแปลง + kurtosis + การเงียบ ; ไม่ส่งข้อมูลเกินกำหนด = OFFLINE เสมอ */
export function modelOf({ zone, stale, pct, kurt, ml = null }) {
  if (stale === 2) return 'OFFLINE'
  if (ml) return ml
  if (zone === 'C' || zone === 'D' || (pct !== null && pct >= 0.5) || (kurt !== null && kurt >= 5)) return 'ANOMALY'
  if (stale === 1 || (pct !== null && pct >= TREND_PCT) || (kurt !== null && kurt >= 4)) return 'WATCH'
  return 'NORMAL'
}
/** สีแถบซ้าย: off | bad (โซน C/D) | watch (ผิดปกติ/เฝ้าดู) | ok */
const statusOf = (model, zone) => (model === 'OFFLINE' ? 'off' : zone === 'C' || zone === 'D' ? 'bad' : model === 'ANOMALY' || model === 'WATCH' ? 'watch' : 'ok')

/** "ต้องใส่ใจ" = โซน C/D หรือโมเดลเป็น ANOMALY -- ใช้ร่วมกันทั้งตัวเลข KPI และตัวกรอง (ไม่ดูสถานะ OFFLINE: เครื่องที่เงียบแต่ค่าล่าสุดอยู่โซน D ยังต้องนับ) */
export const needsAttention = a => a.zone === 'C' || a.zone === 'D' || a.model === 'ANOMALY'

const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`
const byName = (a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0)

// ชื่อเครื่องจักร/มอเตอร์: ใช้จาก config/sensors.json ก่อน ถ้าว่างใช้ชื่อที่ดึงจาก Vib-Guard API (apiNames) เป็นตัวสำรอง
const machineOf = dev => dev?.machine || dev?.apiNames?.machine || ''
const motorOf = dev => dev?.motor || dev?.apiNames?.equipment || ''

function sensorRow(s, pct, model) {
  const motor = s.motor || motorOf(s.dev)
  return {
    kind: 'sensor', id: s.id, dv: s.dv, co: s.co, motor,
    name: s.dev?.apiNames?.sensor || s.dev?.position || s.dv,
    sub: [s.dev?.config?.model, s.dv].filter(Boolean).join(' · '),
    zone: s.zone, model, status: statusOf(model, s.zone),
    vel: s.vel, acc: s.last?.rms ? s.last.rms.map(acc) : null, v: s.v ?? s.acc,
    kurt: s.kurt, temp: s.temp, pct, days: s.days, stale: s.stale, concern: s.concern,
  }
}

/** สรุปกลุ่มเซนเซอร์: เซนเซอร์ที่แย่ที่สุด, โซนที่แย่ที่สุด, model ที่รุนแรงที่สุด, ส่งข้อมูลล่าสุดเมื่อไร */
function aggregate(srows) {
  const live = srows.filter(r => r.model !== 'OFFLINE')
  const pool = live.length ? live : srows
  const worst = pool.slice().sort((a, b) => (ZONE_RANK[b.zone] || 0) - (ZONE_RANK[a.zone] || 0) || (b.v ?? -1) - (a.v ?? -1))[0]
  const zones = srows.map(r => r.zone).filter(Boolean)
  const days = srows.map(r => r.days).filter(d => d !== null)
  return {
    worst,
    zone: zones.length ? zones.reduce((m, z) => (ZONE_RANK[z] > ZONE_RANK[m] ? z : m)) : null,
    model: live.length ? live.reduce((m, r) => (MODEL_RANK[r.model] > MODEL_RANK[m] ? r.model : m), 'NORMAL') : 'OFFLINE',
    days: days.length ? Math.min(...days) : null,
    concern: Math.max(...srows.map(r => r.concern)),
  }
}

/** ระดับอุปกรณ์/มอเตอร์ (unit): แสดงแค่ภาพรวมโซน/model ของเซนเซอร์ข้างใน */
function unitRow(machine, motor, srows) {
  const g = aggregate(srows)
  return {
    kind: 'unit', id: `u:${machine}|${motor}`, name: motor, sub: plural(srows.length, 'sensor'),
    zone: g.zone, model: g.model, status: statusOf(g.model, g.zone), days: g.days, concern: g.concern,
    sensors: srows.slice().sort(byName),
  }
}

function assetRow(name, unmapped, srows) {
  const g = aggregate(srows)
  const byMotor = new Map(), loose = []
  srows.forEach(r => { if (r.motor) { if (!byMotor.has(r.motor)) byMotor.set(r.motor, []); byMotor.get(r.motor).push(r) } else loose.push(r) })
  const units = [...byMotor].map(([m, rs]) => unitRow(name, m, rs)).sort(byName)
  const temps = srows.map(r => r.temp).filter(t => t !== null)
  return {
    kind: 'machine', id: 'a:' + name, name, unmapped,
    sub: [byMotor.size ? plural(byMotor.size, 'unit') : '', plural(srows.length, 'sensor'), unmapped ? 'ยังไม่ระบุเครื่องจักร' : ''].filter(Boolean).join(' · '),
    zone: g.zone, model: g.model, status: statusOf(g.model, g.zone),
    vel: g.worst.vel, acc: g.worst.acc, v: g.worst.v, kurt: g.worst.kurt,
    temp: temps.length ? Math.max(...temps) : null,
    pct: g.worst.pct, days: g.days, concern: g.concern,
    sensors: srows.slice().sort(byName),
    children: unmapped ? [] : [...units, ...loose.sort(byName)],     // เครื่องที่ยังไม่ระบุชื่อ = เซนเซอร์เดียว ไม่ต้องกางซ้ำ
  }
}

/** รายการแถวที่แสดงจริง (แบน) ตามสถานะกาง/พับ ; isOpen(id, ค่าเริ่มต้น) -> boolean
 *  machine พับไว้ก่อน, unit กางไว้ก่อนเมื่อกาง machine */
export function flatRows(assets, isOpen) {
  const out = []
  for (const a of assets) {
    const kids = a.children || []
    const ao = isOpen(a.id, false)
    out.push({ row: a, level: 0, expandable: kids.length > 0, open: ao })
    if (!ao) continue
    for (const k of kids) {
      if (k.kind === 'unit') {
        const uo = isOpen(k.id, true)
        out.push({ row: k, level: 1, expandable: k.sensors.length > 0, open: uo })
        if (uo) k.sensors.forEach(s => out.push({ row: s, level: 2, expandable: false, open: false }))
      } else out.push({ row: k, level: 1, expandable: false, open: false })
    }
  }
  return out
}

/** มุมมองของบริษัทหนึ่ง -> { name, assets (เรียงตามความน่ากังวล), kpi } ; ยังไม่โหลดข้อมูล = null */
export function buildCompanyView(company, cache, metas, criteria, now = Date.now()) {
  if (!company || !cache[company.name]) return null
  const recs = cache[company.name]
  const by = {}
  recs.forEach(r => (by[r.dv] = by[r.dv] || []).push(r))
  Object.values(by).forEach(a => a.sort((x, y) => (x.t < y.t ? -1 : 1)))

  let alarms24 = 0
  const sensors = buildFleet({ companies: [company], cache, metas }, criteria, now).map(s => {
    const rs = by[s.dv] || []
    const pct = rs.length ? vs30(rs) : null
    rs.forEach(r => {
      if (Date.parse(r.t) > now - DAY) { const z = severity(r, s.dev, criteria)?.zone; if (z === 'C' || z === 'D') alarms24++ }
    })
    return sensorRow(s, pct, modelOf({ zone: s.zone, stale: s.stale, pct, kurt: s.kurt, ml: mlStatus(s.dev?.live?.mlStatus) }))
  })
  // Alarms 24h: ใช้ประวัติ alert จริงจาก Vib-Guard (manifest.alerts) ถ้ามี ; ไม่มี = ประมาณจาก capture ที่อยู่โซน C/D (ข้างบน)
  if (Array.isArray(company.alerts)) alarms24 = company.alerts.filter(a => !a.rem && Date.parse(a.t) > now - DAY).length

  const groups = new Map()
  sensors.forEach(s => {
    const dev = (company.devices || []).find(d => d.dv === s.dv)
    const m = machineOf(dev)
    const k = m || 'dv:' + s.dv
    if (!groups.has(k)) groups.set(k, { name: m || s.dv, unmapped: !m, rows: [] })
    groups.get(k).rows.push(s)
  })
  const assets = [...groups.values()].map(g => assetRow(g.name, g.unmapped, g.rows))
    .sort((a, b) => b.concern - a.concern || (b.v ?? 0) - (a.v ?? 0) || byName(a, b))

  const scored = assets.filter(a => a.zone)
  const score = scored.length ? Math.round(mean(scored.map(a => ZONE_SCORE[a.zone]))) : null
  const cd = assets.filter(a => a.zone === 'C' || a.zone === 'D').length
  const anomaly = assets.filter(a => a.model === 'ANOMALY').length
  return {
    name: company.name, assets, sensors,
    kpi: {
      score, grade: score === null ? null : gradeOf(score), scored: scored.length, machines: assets.length,
      attention: assets.filter(needsAttention).length, cd, anomaly,
      sensorsTotal: sensors.length, reporting: sensors.filter(s => s.stale < 2).length, offline: sensors.filter(s => s.stale === 2).length,
      alarms24, above30: sensors.filter(s => s.pct !== null && s.pct > TREND_PCT).length,
    },
  }
}
