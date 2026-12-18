import { ref, reactive, computed, watch, onMounted, onUnmounted } from 'vue'
import { getManifest, getCompany, getMeta, getLo, getStatus, rescan, CAN_RESCAN } from '../api'
import { key, f } from '../utils/format'
import { acc, UNIT } from '../utils/units'
import { useSession } from './useSession'

export const NO_MACHINE = '__none'

// state + logic ทั้งหมดของ dashboard (ไม่ยุ่งกับ HTML/CSS)
export function useDashboard() {
  const session = useSession()
  const companies = ref([]), cache = reactive({}), metas = reactive({})   // metas[บริษัท] = { 'dv|เวลา': {sampleRate, battery, ...} }
  const los = reactive({}), loBusy = ref(false)   // los[บริษัท] = { g, nb, items: { 'dv|เวลา': [[X],[Y],[Z]] } } | false (ไม่มีไฟล์) -- โหลดเมื่อซูมเข้าย่านต่ำเท่านั้น
  const co = ref(''), dt = ref('ALL'), ma = ref('ALL'), se = ref('ALL'), sel = ref(null)
  const msg = ref(''), fatal = ref(''), warn = ref(false), busy = ref(false)
  const updated = ref(''), status = ref(null)   // เวลา ingest ล่าสุด + สถานะวงจรดึงข้อมูล

  // ---- ชื่อเครื่องจักร/มอเตอร์ของอุปกรณ์ (มาจาก config/sensors.json ผ่าน manifest) ----
  const devices = computed(() => Object.fromEntries((companies.value.find(c => c.name === co.value)?.devices || []).map(d => [d.dv, d])))
  const info = dv => { const d = devices.value[dv] || {}; return { machine: d.machine || '', motor: d.motor || '', position: d.position || '' } }
  const deviceName = dv => { const i = info(dv); return [i.machine, [i.motor, i.position].filter(Boolean).join(' ')].filter(Boolean).join(' / ') }
  const machines = computed(() => [...new Set(Object.values(devices.value).map(d => d.machine).filter(Boolean))].sort())
  const unmapped = computed(() => Object.values(devices.value).filter(d => !d.machine).length)

  const A = computed(() => cache[co.value] || [])
  const dates = computed(() => [...new Set(A.value.map(r => r.t.slice(0, 10)))].sort())
  const B = computed(() => A.value.filter(r => dt.value === 'ALL' || r.t.startsWith(dt.value)))
  const C = computed(() => ma.value === 'ALL' ? B.value : B.value.filter(r => (info(r.dv).machine || NO_MACHINE) === ma.value))
  const sensors = computed(() => {
    const n = {}; C.value.forEach(r => { n[r.dv] = (n[r.dv] || 0) + 1 })
    return Object.keys(n).sort().map(dv => ({ dv, name: deviceName(dv), count: n[dv] }))
  })
  const R = computed(() => C.value.filter(r => se.value === 'ALL' || r.dv === se.value).sort((a, b) => (a.t < b.t ? -1 : 1)))
  const rows = computed(() => R.value.slice().reverse())
  const cur = computed(() => R.value.find(r => key(r) === sel.value) || R.value[R.value.length - 1])
  const peakMax = computed(() => Math.max(...R.value.map(r => Math.max(...r.peak))))

  // capture ที่ผู้ใช้คลิกเลือกเอง (ไม่นับค่าเริ่มต้น = ล่าสุด) -> 4 ช่อง KPI เปลี่ยนเป็นค่าของ capture นั้น
  const picked = computed(() => sel.value ? R.value.find(r => key(r) === sel.value) || null : null)
  const mx = (rs, g) => rs.reduce((m, r) => Math.max(m, ...g(r)), 0)
  const kpis = computed(() => {
    if (!R.value.length) return []
    const rs = picked.value ? [picked.value] : R.value
    return [
      ['captures', picked.value ? `1 / ${R.value.length}` : R.value.length],
      [picked.value ? 'RMS (capture ที่เลือก)' : 'RMS สูงสุด', f(acc(mx(rs, r => r.rms))) + ' ' + UNIT],
      [picked.value ? 'Peak (capture ที่เลือก)' : 'Peak สูงสุด', f(acc(mx(rs, r => r.peak)), 1) + ' ' + UNIT],
      [picked.value ? 'เวลาที่เลือก' : 'ล่าสุด', rs[rs.length - 1].t.replace('T', ' ').slice(5, 16)],
    ]
  })

  // ข้อมูลเสริมของ capture ที่แสดงอยู่ (sample rate, battery, ...) และของอุปกรณ์ (สเปกมอเตอร์, config, telemetry ล่าสุด)
  const curMeta = computed(() => cur.value ? (metas[co.value] || {})[key(cur.value)] || null : null)
  const curLo = computed(() => { const e = los[co.value]; const p = e && cur.value ? e.items?.[key(cur.value)] : null; return p ? { g: e.g, nb: e.nb, p } : null })
  const loState = computed(() => (loBusy.value ? 'loading' : los[co.value] === false || (los[co.value] && !curLo.value) ? 'missing' : ''))
  async function loadLo() {
    const c = co.value
    if (los[c] !== undefined || loBusy.value) return
    loBusy.value = true
    try { los[c] = (await getLo(c)) || false } finally { loBusy.value = false }
  }
  const curDevice = computed(() => cur.value ? devices.value[cur.value.dv] || null : null)
  const deviceOf = dv => devices.value[dv] || null
  const history = computed(() => cur.value ? A.value.filter(r => r.dv === cur.value.dv) : [])      // ประวัติทั้งหมดของเซนเซอร์ตัวที่แสดงอยู่ (ไม่ขึ้นกับตัวกรองวันที่) ใช้วาดกราฟแนวโน้ม
  const tempOf = r => { const t = (metas[co.value] || {})[key(r)]?.temperature; return typeof t === 'number' ? t : null }
  const subtitle = computed(() => !co.value ? '' : co.value + ' · ' + (A.value.length
    ? `${A.value.length} captures · ${dates.value.length} วัน · ${dates.value[0]} → ${dates.value[dates.value.length - 1]}` : 'ยังไม่มีข้อมูล'))

  async function load(c) {
    if (cache[c]) return
    getMeta(c).then(m => { metas[c] = (m && m.captures) || {} })   // ไม่รอ: ข้อมูลหลักแสดงก่อน meta ตามมาเอง
    try { cache[c] = await getCompany(c) } catch { cache[c] = []; msg.value = `โหลดข้อมูล ${c} ไม่สำเร็จ` }
  }
  const loadAll = () => Promise.all(companies.value.map(c => load(c.name)))   // หน้าภาพรวมต้องใช้ข้อมูลทุกบริษัท
  async function selectCompany(c) { co.value = c; dt.value = 'ALL'; ma.value = 'ALL'; se.value = 'ALL'; msg.value = ''; await load(c) }
  function selectDate(d) { dt.value = d; if (se.value !== 'ALL' && !sensors.value.some(x => x.dv === se.value)) se.value = 'ALL' }   // คงเซนเซอร์ที่เลือกไว้ ถ้าวันใหม่ยังมีข้อมูลของเซนเซอร์นั้น
  async function init(keep) {
    try { const m = await getManifest(); companies.value = m.companies; updated.value = m.updated || ''; fatal.value = '' }
    catch { fatal.value = session.platform ? 'ยังไม่มีข้อมูล (data/manifest.json) — รอระบบดึงข้อมูลรอบแรก หรือรัน ingest.py แล้วรีเฟรช' : 'ยังไม่มีข้อมูลให้แสดง กรุณาลองใหม่ภายหลัง หรือติดต่อทีมแอดมิน'; return }
    status.value = await getStatus()
    const c = companies.value.some(x => x.name === keep) ? keep : (companies.value.find(x => x.count) || companies.value[0] || {}).name || ''
    if (c) await selectCompany(c)
  }
  async function reload() {
    const k = co.value, was = Object.keys(cache)   // บริษัทที่เคยโหลดไว้ (หน้าภาพรวมโหลดครบทุกบริษัท)
    Object.keys(cache).forEach(c => delete cache[c])
    Object.keys(metas).forEach(c => delete metas[c])
    Object.keys(los).forEach(c => delete los[c])
    await init(k)
    // init โหลดเฉพาะบริษัทที่เลือก -- ต้องโหลดบริษัทอื่นที่เคยแสดงอยู่กลับมาด้วย ไม่งั้นหน้าภาพรวมเหลือบริษัทเดียวจนกว่าจะกด F5
    if (!fatal.value) await Promise.all(was.filter(n => companies.value.some(c => c.name === n)).map(load))
  }
  async function refresh() {
    busy.value = true; warn.value = false
    if (CAN_RESCAN && session.platform) { try { await rescan() } catch { warn.value = true } }
    await reload()
    busy.value = false
  }

  // ตรวจทุก 5 นาที: ถ้า ingest รอบใหม่เสร็จ (manifest.updated เปลี่ยน) โหลดข้อมูลใหม่เอง ไม่ต้องกดรีเฟรช
  let timer
  const poll = async () => { try { if ((await getManifest()).updated !== updated.value) await reload(); else status.value = await getStatus() } catch { /* ลองใหม่รอบหน้า */ } }
  onMounted(() => { if (import.meta.env.MODE !== 'test') timer = setInterval(poll, 5 * 60 * 1000) })
  onUnmounted(() => clearInterval(timer))
  // ถือว่าค้างเมื่อไม่มีรอบสำเร็จนานกว่า 1.5 เท่าของรอบปกติ
  const stale = computed(() => !!status.value?.lastOk && Date.now() - Date.parse(status.value.lastOk) > 1.5 * (status.value.intervalMinutes || 230) * 60000)
  watch([co, dt, ma, se], () => { sel.value = null })
  watch(ma, () => { se.value = 'ALL' })

  return { cache, metas, loadAll, updated, status, stale, companies, co, dt, ma, se, sel, msg, fatal, warn, busy, A, B, C, R, rows, cur, peakMax, kpis, curMeta, curDevice, deviceOf, history, tempOf, curLo, loState, loadLo, subtitle,
    sensors, machines, unmapped, info, deviceName, selectCompany, selectDate, init, refresh, get canRescan() { return CAN_RESCAN && session.platform } }
}