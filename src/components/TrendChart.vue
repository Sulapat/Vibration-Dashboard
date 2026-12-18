<template>
  <div>
    <div class="ctl">
      <label>แสดง
        <select class="sel" v-model="metric">
          <option v-for="m in METRICS" :key="m.id" :value="m.id" :disabled="m.id === 'vel' && !hasVel">{{ m.label }}</option>
        </select>
      </label>
      <label>ช่วง
        <select class="sel" v-model="range">
          <option value="0">ทั้งหมด</option><option value="90">90 วัน</option><option value="30">30 วัน</option><option value="7">7 วัน</option><option value="1">1 วัน</option>
        </select>
      </label>
      <label class="chip" :class="{ on: showTemp && hasTemp, off: !hasTemp }"><input type="checkbox" v-model="showTemp" :disabled="!hasTemp" /><i class="dot"></i>อุณหภูมิเซนเซอร์</label>
      <span class="n">{{ pts.length }} captures{{ buckets.length < pts.length ? ' (ย่อเหลือ ' + buckets.length + ' จุด โดยเก็บค่าสูงสุดของแต่ละช่วง)' : '' }}</span>
      <span class="sv">
        <button class="sel btn-s" :disabled="!pts.length" title="ส่งออกค่าทุก capture ในช่วงที่เลือกเป็น CSV (เปิดใน Excel ได้)" @click="exportCsv">⬇ CSV</button>
        <button class="sel btn-s" :disabled="!buckets.length" title="บันทึกกราฟเป็นรูป PNG" @click="exportPng">⬇ PNG</button>
        <button class="sel btn-s" :disabled="!dv" @click="evOpen = !evOpen">บันทึกเหตุการณ์{{ evs.length ? ' (' + evs.length + ')' : '' }}</button>
      </span>
    </div>
    <div v-if="metric === 'vel' && !hasVel" class="hint">ข้อมูลชุดนี้ยังไม่มีค่าความเร็ว — รัน <b>python ingest.py --full</b> หนึ่งครั้ง</div>
    <div v-else-if="metric === 'vel'" class="hint">{{ clsText }}</div>
    <div v-if="evOpen && dv" class="evbox">
      <form class="evform" @submit.prevent="addEv">
        <input v-model="evT" type="datetime-local" required />
        <input v-model="evText" class="evtext" maxlength="200" placeholder="เช่น เปลี่ยนตลับลูกปืน / ขันน็อตฐาน / ปรับโหลด" required />
        <button class="sel btn-s" type="submit">＋ เพิ่ม</button>
      </form>
      <ul v-if="evs.length" class="evlist">
        <li v-for="(e, i) in evs" :key="e.id"><b>{{ i + 1 }}</b> <span class="m">{{ e.t.replace('T', ' ') }}</span> {{ e.text }}
          <button type="button" class="x" title="ลบ" @click="ev.remove(e.id)">×</button></li>
      </ul>
      <div v-else class="m">ยังไม่มีบันทึกของเซนเซอร์นี้ — เวลาเริ่มต้นคือ capture ที่เลือกอยู่</div>
    </div>
    <div v-if="!buckets.length" class="empty">ไม่มีข้อมูลในช่วงที่เลือก</div>
    <div v-else ref="wrap" style="position:relative">
      <svg ref="svg" :viewBox="'0 0 ' + SW + ' ' + SH" style="touch-action:none;user-select:none;cursor:crosshair" @pointermove="move" @pointerleave="hv = null" @click="pick">
        <!-- แถบสีโซน A/B/C/D (เฉพาะ velocity และรู้ Class) -->
        <g v-if="bands">
          <rect v-for="b in bands" :key="b.z" :x="p" :width="PW" :y="b.y0" :height="Math.max(0, b.y1 - b.y0)" :fill="ZONE_COLOR[b.z]" opacity=".10" />
          <g v-for="l in bands.slice(1)" :key="'l' + l.z">
            <line :x1="p" :x2="R" :y1="l.yb" :y2="l.yb" :stroke="ZONE_COLOR[l.z]" stroke-dasharray="5 4" opacity=".9" />
            <text :x="R - 3" :y="l.yb - 3" text-anchor="end" font-size="10" :fill="ZONE_COLOR[l.z]">{{ l.name }} {{ l.at }} mm/s</text>
          </g>
        </g>
        <g v-for="t in yt" :key="'y' + t.l"><line :x1="p" :x2="R" :y1="t.y" :y2="t.y" stroke="var(--ln)" opacity=".6" />
          <text :x="p - 5" :y="t.y + 3.5" text-anchor="end" font-size="10" fill="var(--mut)">{{ t.l }}</text></g>
        <g v-for="t in xt" :key="'x' + t.l"><line :x1="t.x" :x2="t.x" :y1="T0" :y2="xb" stroke="var(--ln)" opacity=".4" />
          <text :x="t.x" :y="xb + 14" text-anchor="middle" font-size="10" fill="var(--mut)">{{ t.l }}</text></g>
        <text :transform="'translate(11 ' + (T0 + xb) / 2 + ') rotate(-90)'" text-anchor="middle" font-size="10" fill="var(--mut)">{{ M.unit }}</text>
        <g v-if="showTemp && hasTemp">
          <g v-for="t in tt" :key="'t' + t.l"><text :x="R + 5" :y="t.y + 3.5" font-size="10" fill="var(--mut)">{{ t.l }}</text></g>
          <text :x="R + 30" :y="T0 - 4" text-anchor="end" font-size="10" fill="var(--mut)">°C</text>
          <polyline fill="none" stroke="var(--mut)" stroke-width="1.2" stroke-dasharray="3 3" :points="tpts" />
        </g>
        <polyline v-for="a in axes" :key="a" fill="none" :stroke="CL[a]" stroke-width="1.3" stroke-linejoin="round" :points="lines[a]" />
        <g v-for="m in marks" :key="m.id" class="evm">
          <title>{{ m.i }}. {{ m.e.t.replace('T', ' ') }} — {{ m.e.text }}</title>
          <line :x1="m.x" :x2="m.x" :y1="T0" :y2="xb" stroke="var(--acc)" stroke-width="1.2" stroke-dasharray="1 3" />
          <circle :cx="m.x" :cy="xb - 7" r="7" fill="var(--acc)" /><text :x="m.x" :y="xb - 3.5" text-anchor="middle" font-size="9" font-weight="700" fill="var(--bg)">{{ m.i }}</text>
        </g>
        <line v-if="selX !== null" :x1="selX" :x2="selX" :y1="T0" :y2="xb" stroke="currentColor" stroke-dasharray="4 3" opacity=".8" />
        <g v-if="hv"><line :x1="hv.x" :x2="hv.x" :y1="T0" :y2="xb" stroke="currentColor" stroke-dasharray="2 3" opacity=".6" />
          <circle v-for="a in axes" :key="'c' + a" :cx="hv.x" :cy="Y(hv.b.v[a])" r="3" :fill="CL[a]" /></g>
        <g transform="translate(52 0)"><g v-for="a in axes" :key="'lg' + a" :transform="'translate(' + a * 120 + ' 8)'">
          <rect width="12" height="3" y="-4" :fill="CL[a]" /><text x="16" font-size="10" fill="var(--mut)">{{ NM[a] }}</text></g></g>
      </svg>
      <div v-if="hv" class="tt" :style="hv.style">
        <div><b>{{ hv.b.r.t.replace('T', ' ') }}</b></div>
        <div v-for="a in axes" :key="'tv' + a"><span class="sw" :style="{ background: CL[a] }"></span>{{ NM[a] }}: {{ fmt(hv.b.v[a]) }} {{ M.unit }}</div>
        <div v-if="hv.b.temp !== null">อุณหภูมิ: {{ hv.b.temp.toFixed(1) }} °C</div>
        <div v-if="hv.zone">Zone <b :style="{ color: ZONE_COLOR[hv.zone] }">{{ hv.zone }}</b> · {{ ZONES[hv.zone].name }}</div>
      </div>
    </div>
    <div class="cap">เส้นประแนวตั้ง = capture ที่เลือกอยู่ · คลิกบนกราฟเพื่อเลือก capture · Kurtosis สูงต่อเนื่อง (&gt; ~4–5) มักเป็นสัญญาณตลับลูกปืนผิดปกติระยะแรก</div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { CL, NM } from '../utils/constants'
import { ticks, nice } from '../utils/axis'
import { key } from '../utils/format'
import { acc, UNIT } from '../utils/units'
import { ZONES } from '../utils/iso10816'
import { zoneOf } from '../utils/criteria'
import { ZONE_COLOR, limitsFor } from '../utils/severity'
import { useEvents } from '../utils/events'
import { downloadCsv, svgToPng, safeName } from '../utils/exporter'

const props = defineProps({ rows: { type: Array, default: () => [] }, cur: Object, criteria: Object, device: Object, tempOf: { type: Function, default: () => null } })
const emit = defineEmits(['select'])

const METRICS = [
  { id: 'vel',  label: 'ความเร็ว RMS (mm/s)', unit: 'mm/s', get: (r, i) => r.vel?.[i] },
  { id: 'rms',  label: 'ความเร่ง RMS',        unit: UNIT,   get: (r, i) => acc(r.rms[i]) },
  { id: 'peak', label: 'ความเร่ง Peak',       unit: UNIT,   get: (r, i) => acc(r.peak[i]) },
  { id: 'kurt', label: 'Kurtosis',            unit: '',     get: (r, i) => r.kurt[i] },
]
const SW = 900, p = 48, T0 = 22, PH = 190, xb = T0 + PH, SH = xb + 30
const hasVel = computed(() => props.rows.some(r => Array.isArray(r.vel)))
const metric = ref(hasVel.value ? 'vel' : 'rms'), range = ref('0'), showTemp = ref(false), hv = ref(null)
watch(hasVel, (v, was) => { if (!v && metric.value === 'vel') metric.value = 'rms'; else if (v && !was) metric.value = 'vel' })
const M = computed(() => METRICS.find(m => m.id === metric.value))
const axes = computed(() => (props.rows[0]?.rms?.length ? [...props.rows[0].rms.keys()] : [0, 1, 2]))
const fmt = v => (v === undefined || v === null ? '—' : Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(2))

const tOf = r => Date.parse(r.t)
const pts = computed(() => {
  const rs = props.rows
  if (!rs.length) return []
  const days = +range.value
  const t1 = tOf(rs[rs.length - 1]), t0 = days ? t1 - days * 864e5 : -Infinity
  return rs.filter(r => tOf(r) >= t0)
})
const hasTemp = computed(() => pts.value.some(r => typeof props.tempOf(r) === 'number'))
const MAXP = 600
const buckets = computed(() => {   // ข้อมูลหนาแน่น -> รวมเป็นช่วงละหลาย capture เก็บค่าสูงสุดต่อแกน (เหมาะกับการดูแนวโน้มความรุนแรง)
  const rs = pts.value, k = Math.max(1, Math.ceil(rs.length / MAXP)), out = []
  for (let i = 0; i < rs.length; i += k) {
    const g = rs.slice(i, i + k), v = axes.value.map(a => Math.max(...g.map(r => M.value.get(r, a)).filter(x => typeof x === 'number'), -Infinity))
    if (v.some(x => x === -Infinity)) continue
    const worst = g.reduce((b, r) => (Math.max(...axes.value.map(a => M.value.get(r, a) ?? -Infinity)) > Math.max(...axes.value.map(a => M.value.get(b, a) ?? -Infinity)) ? r : b), g[0])
    const ts = g.map(r => props.tempOf(r)).filter(x => typeof x === 'number')
    out.push({ t: tOf(g[g.length - 1]), r: worst, v, temp: ts.length ? ts.reduce((s, x) => s + x, 0) / ts.length : null })
  }
  return out
})

const L = computed(() => (metric.value === 'vel' ? limitsFor(props.device, props.criteria) : null))
const clsText = computed(() => (L.value
  ? `${L.value.cls.name}${L.value.cls.short ? ' (' + L.value.cls.short + ')' : ''} — แถบสีและเส้นขอบโซนตามเกณฑ์ที่เลือกในแถบซ้าย`
  : 'ไม่พบ Class ที่ตรงกับเครื่องนี้ (ต้องมี Rated Power และ Mounting ที่ระบุว่า Rigid/Flexible) จึงไม่แสดงโซน'))

const tMin = computed(() => (buckets.value.length ? buckets.value[0].t : 0))
const tMax = computed(() => (buckets.value.length ? buckets.value[buckets.value.length - 1].t : 1))
const rightPad = computed(() => (showTemp.value && hasTemp.value ? 40 : 14))
const R = computed(() => SW - rightPad.value), PW = computed(() => R.value - p)
const X = t => p + (t - tMin.value) / ((tMax.value - tMin.value) || 1) * PW.value
const yTop = computed(() => {
  const dmax = Math.max(0, ...buckets.value.flatMap(b => b.v)) * 1.08 || 1
  const need = L.value ? Math.max(dmax, L.value.lim[1] * 1.15) : dmax    // ให้เห็นเส้น B|C เสมอ
  const tk = ticks(0, need, 4)
  return tk.o[tk.o.length - 1] < need ? tk.o[tk.o.length - 1] + tk.st : tk.o[tk.o.length - 1]
})
const Y = v => xb - Math.min(Math.max(v, 0), yTop.value) / yTop.value * PH
const yt = computed(() => { const tk = ticks(0, yTop.value, 4); return tk.o.map(u => ({ y: Y(u), l: u.toFixed(tk.dec) })) })
const xt = computed(() => {
  const span = tMax.value - tMin.value, n = 6, short = span < 3 * 864e5
  return Array.from({ length: n + 1 }, (_, i) => {
    const t = tMin.value + span * i / n, d = new Date(t), pad = x => String(x).padStart(2, '0')
    return { x: X(t), l: `${pad(d.getMonth() + 1)}-${pad(d.getDate())}${short ? ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes()) : ''}` }
  })
})
const lines = computed(() => axes.value.map(a => buckets.value.map(b => X(b.t).toFixed(1) + ',' + Y(b.v[a]).toFixed(1)).join(' ')))

const bands = computed(() => {
  if (!L.value) return null
  const [ab, bc, cd] = L.value.lim, edges = [0, ab, bc, cd, Infinity], zs = ['A', 'B', 'C', 'D']
  return zs.map((z, i) => ({ z, y0: Y(Math.min(edges[i + 1], yTop.value)), y1: Y(edges[i]), yb: Y(edges[i]), at: edges[i], name: i ? zs[i - 1] + '|' + z : '' }))
    .filter(b => b.y1 > b.y0 - 0.01 && (b.at < yTop.value || b.z === 'A'))
})
const tR = computed(() => {
  const ts = buckets.value.map(b => b.temp).filter(x => x !== null)
  if (!ts.length) return null
  let lo = Math.min(...ts), hi = Math.max(...ts); if (hi - lo < 4) { lo -= 2; hi += 2 }
  const pad = (hi - lo) * .1; return [lo - pad, hi + pad]
})
const TY = v => xb - (v - tR.value[0]) / (tR.value[1] - tR.value[0]) * PH
const tt = computed(() => (tR.value ? ticks(tR.value[0], tR.value[1], 3).o.map(u => ({ y: TY(u), l: String(+u.toFixed(1)) })) : []))
const tpts = computed(() => (tR.value ? buckets.value.filter(b => b.temp !== null).map(b => X(b.t).toFixed(1) + ',' + TY(b.temp).toFixed(1)).join(' ') : ''))

const selX = computed(() => { const t = props.cur ? tOf(props.cur) : NaN; return Number.isFinite(t) && t >= tMin.value && t <= tMax.value ? X(t) : null })

const svg = ref(null), wrap = ref(null)
const near = x => buckets.value.reduce((b, c) => (Math.abs(X(c.t) - x) < Math.abs(X(b.t) - x) ? c : b), buckets.value[0])
function pos(e) { const q = svg.value.getBoundingClientRect(); return (e.clientX - q.left) * SW / q.width }
function move(e) {
  const x = pos(e); if (x < p || x > R.value || !buckets.value.length) { hv.value = null; return }
  const b = near(x), w = wrap.value.getBoundingClientRect(), mx = e.clientX - w.left, my = e.clientY - w.top
  const zone = metric.value === 'vel' && L.value ? zoneOf(Math.max(...b.v), L.value.lim) : null
  hv.value = { b, x: X(b.t), zone, style: { left: mx + (mx > w.width / 2 ? -14 : 14) + 'px', top: my + 14 + 'px', transform: mx > w.width / 2 ? 'translateX(-100%)' : '' } }
}
// บันทึกเหตุการณ์ + ส่งออก
const ev = useEvents(), evOpen = ref(false), evText = ref(''), evT = ref('')
const dv = computed(() => props.cur?.dv || props.rows[0]?.dv || '')
const evs = computed(() => (dv.value ? ev.of(dv.value) : []))
watch([evOpen, () => props.cur], () => { if (evOpen.value && props.cur && !evT.value) evT.value = props.cur.t.slice(0, 16) }, { immediate: true })
watch(dv, () => { evT.value = '' })
const addEv = () => { if (ev.add(dv.value, evT.value, evText.value)) evText.value = '' }
const marks = computed(() => evs.value.map((e, i) => ({ e, i: i + 1, id: e.id, t: Date.parse(e.t) }))
  .filter(m => buckets.value.length && m.t >= tMin.value && m.t <= tMax.value).map(m => ({ ...m, x: X(m.t) })))
const exportCsv = () => {
  const ax = axes.value, head = ['time', 'sensor']
  ;['vel_mm_s', 'rms', 'peak', 'kurtosis'].forEach(n => ax.forEach(a => head.push(`${n}_${'XYZ'[a] ?? a}`)))
  head.push('temp_C', 'zone')
  const body = pts.value.map(r => {
    const vmax = Array.isArray(r.vel) && r.vel.length ? Math.max(...r.vel) : null
    return [r.t.replace('T', ' '), r.dv, ...ax.map(a => r.vel?.[a]), ...ax.map(a => r.rms[a]), ...ax.map(a => r.peak[a]), ...ax.map(a => r.kurt[a]),
      props.tempOf(r), vmax !== null && L.value ? zoneOf(vmax, L.value.lim) : '']
  })
  downloadCsv(`trend_${safeName(dv.value)}.csv`, [head, ...body])
}
const exportPng = () => svg.value && svgToPng(svg.value, `trend_${safeName(dv.value)}_${metric.value}.png`)
const pick = () => { if (hv.value) emit('select', key(hv.value.b.r)) }
</script>

<style scoped>
.ctl { display: flex; gap: 14px; flex-wrap: wrap; align-items: center; margin-bottom: 8px; font: 12px var(--sans); color: var(--mut); }
.ctl label { display: flex; gap: 6px; align-items: center; }
.ctl label.off { opacity: .45; cursor: default; }
.ctl .sel { min-width: 0; }
.ctl .n { font: 11px var(--num); }
.ctl .sv { display: flex; gap: 10px; margin-left: auto; }
.hint { font-size: 12px; color: var(--mut); margin: 0 0 6px; }
.empty { padding: 20px; text-align: center; color: var(--mut); }
.cap { font: 12px var(--num); color: var(--mut); margin: 8px 0 2px; }
.tt { position: absolute; pointer-events: none; background: var(--bg); border: 1px solid var(--ln); padding: 6px 9px; font-size: 11px; line-height: 1.5; white-space: nowrap; z-index: 5; }
.btn-s { min-width: 0; padding: 4px 10px; }
.m { color: var(--mut); font-size: 11px; }
.evbox { margin: 0 0 8px; padding: 8px 10px; border: 1px solid var(--ln); border-radius: 6px; font: 12px var(--sans); }
.evform { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.evform input { font: inherit; padding: 5px 8px; background: var(--card); color: var(--fg); border: 1px solid var(--ln); border-radius: 6px; }
.evform .evtext { flex: 1; min-width: 200px; }
.evlist { list-style: none; margin: 8px 0 0; padding: 0; }
.evlist li { padding: 3px 0; border-top: 1px solid var(--ln); }
.evlist b { display: inline-block; min-width: 18px; text-align: center; background: var(--acc); color: var(--bg); border-radius: 9px; font-size: 10px; margin-right: 4px; }
.evlist .x { float: right; background: none; border: 0; color: var(--mut); cursor: pointer; font-size: 15px; line-height: 1; }
.evlist .x:hover { color: var(--warn); }
.sw { display: inline-block; width: 10px; height: 3px; margin-right: 6px; vertical-align: middle; }
</style>