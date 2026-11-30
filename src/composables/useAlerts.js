// ระบบแจ้งเตือน: เซนเซอร์ที่ capture ล่าสุดอยู่ Zone C (Unsatisfactory) หรือ Zone D (Unacceptable)
//  - รายการ + ตัวเลขบนกระดิ่ง = ทุกเซนเซอร์ที่ยังอยู่ใน C/D ; "รับทราบ" แล้วไม่นับเป็นตัวเลขแดง
//  - รับทราบแล้วจะแจ้งใหม่เมื่อ (ก) ยกระดับ C -> D หรือ (ข) กลับมาปกติแล้วเข้า C/D อีกครั้ง
//  - ป๊อปอัป/เสียง/Notification ของเบราว์เซอร์ เกิดเฉพาะ "การเปลี่ยนแปลงระหว่างที่เปิดหน้าอยู่" (ไม่เด้งซ้ำทุกครั้งที่เปิดหน้า)
//  - สถานะรับทราบและการตั้งค่าเก็บในเบราว์เซอร์นี้ (localStorage) ไม่ได้ซิงก์ข้ามเครื่อง/ผู้ใช้
import { reactive, computed, watch, shallowRef } from 'vue'
import { buildFleet, ZONE_RANK } from '../utils/fleet'
import { ZONES } from '../utils/iso10816'
import { href } from '../router'
import { useCriteria } from './useCriteria'

const LS_ACK = 'vg.alertAck.v1', LS_PREF = 'vg.alertPref.v1'
const read = (k, d) => { try { return { ...d, ...JSON.parse(localStorage.getItem(k)) } } catch { return d } }
const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch { /* ไม่เป็นไร */ } }

const st = reactive({ ack: read(LS_ACK, {}), pref: read(LS_PREF, { desktop: false, sound: false }), toasts: [], open: false })
watch(() => st.ack, v => write(LS_ACK, v), { deep: true })
watch(() => st.pref, v => write(LS_PREF, v), { deep: true })

const dashRef = shallowRef(null)
const list = shallowRef([])          // รายการแจ้งเตือนล่าสุดที่ "เชื่อถือได้" (ไม่กะพริบหายระหว่างโหลดข้อมูลใหม่)
let cr = null, started = false, prev = null, tid = 0, baseTitle = ''

const isNew = a => { const k = st.ack[a.id]; return !k || ZONE_RANK[k.zone] < ZONE_RANK[a.zone] }
export const AXES = ['X', 'Y', 'Z']

function beep() {
  try {
    const C = window.AudioContext || window.webkitAudioContext, a = new C(), o = a.createOscillator(), g = a.createGain()
    o.connect(g); g.connect(a.destination); o.type = 'sine'; o.frequency.value = 880
    g.gain.setValueAtTime(0.0001, a.currentTime); g.gain.exponentialRampToValueAtTime(0.2, a.currentTime + 0.03); g.gain.exponentialRampToValueAtTime(0.0001, a.currentTime + 0.7)
    o.start(); o.stop(a.currentTime + 0.75); setTimeout(() => a.close(), 1000)
  } catch { /* เบราว์เซอร์ไม่อนุญาตเสียง */ }
}

export const canDesktop = typeof window !== 'undefined' && 'Notification' in window && window.isSecureContext   // เปิดผ่าน http://192.168.x.x จะใช้ไม่ได้ (ต้อง https หรือ localhost)

function title(a) { return `${a.zone === 'D' ? '🔴' : '🟠'} Zone ${a.zone} · ${ZONES[a.zone].name}` }
function body(a) {
  const name = [a.machine, [a.motor, a.position].filter(Boolean).join(' ')].filter(Boolean).join(' / ') || a.dv
  return `${a.co} · ${name} — ${a.v.toFixed(2)} mm/s`
}

function notify(a) {
  const t = { id: ++tid, zone: a.zone, title: title(a), text: body(a), href: href.analyze(a.co, a.dv) }
  st.toasts.push(t); if (st.toasts.length > 4) st.toasts.shift()
  if (a.zone === 'C') setTimeout(() => dismissToast(t.id), 12000)   // Zone D ค้างจนกว่าจะปิดเอง
  if (st.pref.sound && a.zone === 'D') beep()
  if (st.pref.desktop && canDesktop && Notification.permission === 'granted') {
    try { const n = new Notification(t.title, { body: t.text, tag: a.id }); n.onclick = () => { window.focus(); location.hash = t.href; n.close() } } catch { /* ไม่เป็นไร */ }
  }
}
export const dismissToast = id => { const i = st.toasts.findIndex(t => t.id === id); if (i >= 0) st.toasts.splice(i, 1) }

function sync(a) {
  const ids = new Set(a.map(x => x.id))
  Object.keys(st.ack).forEach(id => { if (!ids.has(id)) delete st.ack[id] })        // กลับมาปกติแล้ว -> ล้างสถานะรับทราบ
  const now = new Set(a.map(x => x.id + '|' + x.zone))
  if (prev) a.forEach(x => { if (!prev.has(x.id + '|' + x.zone) && isNew(x)) notify(x) })
  prev = now
}

/** เรียกครั้งเดียวหลังข้อมูลพร้อม (App.vue) -- โหลดข้อมูล/เกณฑ์ของทุกบริษัทที่ผู้ใช้เห็น แล้วเฝ้าดูต่อเอง */
export function startAlerts(d) {
  if (started) return
  started = true; dashRef.value = d; cr = useCriteria(); baseTitle = document.title

  const raw = computed(() => {
    const out = []
    for (const c of d.companies) {
      if (!d.cache[c.name]) continue
      for (const r of buildFleet({ companies: [c], cache: d.cache, metas: d.metas }, cr.activeFor(c.name))) {
        if (r.last && (r.zone === 'C' || r.zone === 'D')) out.push({ ...r, id: r.id })
      }
    }
    return out.sort((x, y) => ZONE_RANK[y.zone] - ZONE_RANK[x.zone] || y.v - x.v)
  })
  const ready = computed(() => d.companies.length > 0 && d.companies.every(c => d.cache[c.name] && cr.settledFor(c.name)))
  watch([ready, raw], ([ok, a]) => { if (ok) { list.value = a; sync(a) } }, { immediate: true })

  watch(() => d.companies.map(c => c.name).join('|'), () => { d.loadAll(); cr.ensureAll(d.companies.map(c => c.name)) }, { immediate: true })

  watch(() => unacked.value.length, n => { document.title = (n ? `(${n}) ` : '') + baseTitle }, { immediate: true })
}

const unacked = computed(() => list.value.filter(isNew))

export function useAlerts() {
  return {
    st, alerts: list, unacked,
    counts: computed(() => ({ D: unacked.value.filter(a => a.zone === 'D').length, C: unacked.value.filter(a => a.zone === 'C').length })),
    isNew,
    ack(a) { st.ack[a.id] = { zone: a.zone, t: a.last.t, at: Date.now() } },
    ackAll() { list.value.forEach(a => { st.ack[a.id] = { zone: a.zone, t: a.last.t, at: Date.now() } }) },
    async setDesktop(on) {
      if (!on || !canDesktop) { st.pref.desktop = false; return }
      const p = Notification.permission === 'default' ? await Notification.requestPermission() : Notification.permission
      st.pref.desktop = p === 'granted'
    },
    setSound(on) { st.pref.sound = on; if (on) beep() },   // เล่นตัวอย่างเสียงตอนเปิด (ผ่านเงื่อนไข autoplay ของเบราว์เซอร์ด้วย)
    dismissToast,
  }
}
