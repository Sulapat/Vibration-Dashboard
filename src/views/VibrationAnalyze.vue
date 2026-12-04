<template>
  <div class="layout">
    <!-- sidebar: ตัวกรอง + รายการ captures -->
    <aside v-if="!d.fatal" class="side">
      <div class="side-head">
        <div class="topbar"><a class="back" :href="homeHref()"><span class="ar" aria-hidden="true">←</span>Dashboard</a><span class="tb-r"><AlertCenter /><UserMenu /></span></div>
        <h1>Vibration Analyze</h1>
        <div class="sub">{{ d.subtitle }}</div>
        <div v-if="d.updated" class="sub">ข้อมูลอัปเดตล่าสุด {{ d.updated.replace('T', ' ') }}</div>
        <div class="crit-row">
          <button class="sel crit-btn" :title="cr.active ? cr.active.title : ''" @click="openCrit">{{ critLabel }}</button>
          <button v-if="cr.canEdit" class="sel crit-sm" :disabled="!cr.active" @click="startEdit">✎ Edit</button>
          <button v-if="cr.canEdit" class="sel crit-sm" @click="startAdd">+ Add</button>
        </div>
        <p v-if="cr.saveErr" class="errmsg" role="alert" style="margin-top: 8px">{{ cr.saveErr }}</p>
      </div>
      <div class="side-top">
        <div class="row">
          <span class="lb">company</span>
          <select v-if="session.platform || d.companies.length > 1" class="sel" :value="d.co" @change="d.selectCompany($event.target.value)">
            <option v-for="c in d.companies" :key="c.name" :value="c.name">{{ c.name }} ({{ c.count }})</option>
          </select>
          <button class="sel btn" :disabled="d.busy" @click="d.refresh">
            {{ d.busy ? 'กำลังอ่านข้อมูล…' : d.canRescan ? '↻ อัปเดตข้อมูล' : '↻ โหลดใหม่' }}
          </button>
        </div>

        <div class="row">
          <span class="lb">date</span>
          <div ref="dateBox" class="datew">
            <button class="sel" :disabled="!d.A.length" @click="calOpen = !calOpen">
              {{ d.dt === 'ALL' ? 'เลือกวันที่' : d.dt }} ▾
            </button>
            <button class="sel" @click="d.selectDate('ALL')">ทั้งหมด</button>
            <CalendarPicker v-if="calOpen" :recs="d.A" :sel="d.dt" @pick="pickDate" />
          </div>
        </div>

        <div v-if="d.machines.length" class="row">
          <span class="lb">machine</span>
          <select v-model="d.ma" class="sel">
            <option value="ALL">ทุกเครื่องจักร ({{ d.B.length }})</option>
            <option v-for="m in d.machines" :key="m" :value="m">{{ m }}</option>
            <option v-if="d.unmapped" :value="NO_MACHINE">(ยังไม่ระบุเครื่องจักร)</option>
          </select>
        </div>

        <div class="row">
          <span class="lb">sensor</span>
          <select v-model="d.se" class="sel" :disabled="!d.A.length">
            <option value="ALL">ทั้งหมด ({{ d.C.length }})</option>
            <option v-for="s in d.sensors" :key="s.dv" :value="s.dv">{{ s.name ? s.name + ' — ' : '' }}{{ s.dv }} ({{ s.count }})</option>
          </select>
        </div>
      </div>

      <div v-if="d.R.length" class="side-list">
        <h2 class="side-h">Captures
          <span class="cap-ctl">
            <button class="sel cap-ord" :title="capDesc ? 'เรียงใหม่ → เก่า (กดเพื่อสลับ)' : 'เรียงเก่า → ใหม่ (กดเพื่อสลับ)'" @click="capDesc = !capDesc">{{ capDesc ? '↓ DESC' : '↑ ASC' }}</button>
            <button class="sel cap-ord" :class="{ on: capGroup }" title="จัดกลุ่มตามโซน (D → A) กดหัวกลุ่มเพื่อกาง/พับ" @click="capGroup = !capGroup">▤ โซน</button>
          </span>
        </h2>
        <div class="cap-filters">
            <select v-model="capFilter" class="sel cap-sel" title="กรองตามผลโมเดล/label (หา capture ที่ควรให้ผู้เชี่ยวชาญ label)">
              <option value="ALL">ทุกสถานะ</option><option value="FLAG">⚠ ผิดปกติ (โมเดล)</option><option value="UNLABELED">ยังไม่มี label</option><option value="LABELED">มี label แล้ว</option>
            </select>
            <select v-model="capZone" class="sel cap-sel" title="กรองตามโซน ISO 10816 (ฝั่งใส่ label จะเปลี่ยนตามด้วย)">
              <option value="ALL">ทุกโซน</option><option value="D">Zone D</option><option value="C">Zone C</option><option value="B">Zone B</option><option value="A">Zone A</option><option value="NONE">ไม่ทราบโซน</option>
            </select>
            <select v-model="capRange" class="sel cap-sel" :title="capRows.length + ' / ' + d.rows.length + ' captures'">
              <option v-for="o in CAP_RANGES" :key="o.v" :value="o.v">{{ o.label }}</option>
            </select>
        </div>
        <CaptureZoneList v-if="capGroup" :rows="capRows" :selected="d.cur && key(d.cur)"
          :peak-max="d.peakMax" :info="d.info" :zone-of="zoneOf" :mark="markOf" :show-meta="d.machines.length > 0" @select="k => (d.sel = k)" />
        <CaptureTable v-else compact :rows="capRows" :selected="d.cur && key(d.cur)"
          :peak-max="d.peakMax" :info="d.info" :zone-of="zoneOf" :mark="markOf" :show-meta="d.machines.length > 0" @select="k => (d.sel = k)" />
      </div>
    </aside>

    <!-- เนื้อหาหลัก -->
    <main class="main">
      <h1 v-if="d.fatal">Vibration Analyze</h1>
      <div v-if="d.stale || (d.status && !d.status.ok)" class="alert">
        ⚠ ระบบดึงข้อมูลอัตโนมัติมีปัญหา — สำเร็จล่าสุด {{ d.status.lastOk ? d.status.lastOk.replace('T', ' ').slice(0, 16) : 'ไม่เคย' }}
        <template v-if="!d.status.ok"> · {{ Object.values(d.status.steps).filter(s => s !== 'ok' && !s.startsWith('ok')).join(' | ') }}</template>
      </div>

      <div v-if="d.warn" class="alert">
        ⚠ สั่งสแกนโฟลเดอร์ raw/ ไม่ได้ — รัน <b>npm run ingest</b> (หรือ <b>python ingest.py</b>) แล้วรีเฟรชหน้า
      </div>
      <div v-if="d.fatal" class="empty">{{ d.fatal }}</div>

      <template v-else>
        <div v-if="d.unmapped" class="sub">
          ℹ มี {{ d.unmapped }} อุปกรณ์ที่ยังไม่ได้ตั้งชื่อเครื่องจักร/มอเตอร์ — กรอกในไฟล์ config/sensors.json แล้วรอข้อมูลรอบถัดไป (หรือรัน ingest.py)
        </div>

        <div v-if="!d.R.length" class="empty">
          ยังไม่มีข้อมูลของ {{ d.co }}<template v-if="d.msg"><br />{{ d.msg }}</template>
        </div>
        <template v-else>
          <DeviceHeader :device="d.curDevice" :rec="d.cur" :criteria="cr.active" :label="curLabel" @report="makeReport" />
          <KpiCards :items="d.kpis" style="margin: 14px 0" />
          <div class="card fft-card"><h2>สเปกตรัมความถี่ (FFT)</h2><SpectrumChart :device="d.curDevice" :fs="fsEff" @update:fs="v => (fsUser = v)" :rec="d.cur" :label="curLabel" :lo="d.curLo" :lo-state="d.loState" @want-lo="d.loadLo"
            :baseline="baseline" :base-warn="baseWarn" @set-baseline="setBaseline" @first-baseline="firstBaseline" @clear-baseline="clearBaseline" /></div>
          <DiagnosisPanel :rec="d.cur" :dg="dg" :times="rangeTimes" :all-times="d.history.map(r => r.t)" @goto="pickFromTrend" />
          <div class="card trend-card"><h2>แนวโน้มตามเวลา <span class="sub-h">{{ curLabel }}</span></h2>
            <TrendChart :rows="d.history" :cur="d.cur" :criteria="cr.active" :device="d.curDevice" :temp-of="d.tempOf" @select="pickFromTrend" /></div>
        </template>
      </template>
    </main>

    <!-- sidebar ขวา: Measurement ของ capture ที่เลือก -->
    <MetaPanel v-if="!d.fatal && d.R.length" class="side-r" :rec="d.cur" :meta="d.curMeta" :device="d.curDevice" :criteria="cr.active" />

    <!-- หน้าต่างเกณฑ์ ISO 10816-3 -->
    <CriteriaModal v-model:open="critOpen" :criteria="cr.active" :items="cr.items" :can-delete="cr.canEdit" @select="cr.select" @delete="onCritDelete" />
    <CriteriaEditor v-model:open="editOpen" :initial="editTarget" @save="onCritSave" />

    <!-- รายงานสรุปรายเครื่อง: แสดงในหน้านี้แล้วพิมพ์ด้วย window.print() (ไม่เปิดแท็บใหม่) -->
    <ReportOverlay :report="report" @close="report = null" />
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, nextTick, inject, onMounted, onUnmounted } from 'vue'
import { NO_MACHINE } from '../composables/useDashboard'
import { route, href } from '../router'
import { key } from '../utils/format'
import CalendarPicker from '../components/CalendarPicker.vue'
import SpectrumChart from '../components/SpectrumChart.vue'
import KpiCards from '../components/KpiCards.vue'
import MetaPanel from '../components/MetaPanel.vue'
import DeviceHeader from '../components/DeviceHeader.vue'
import CaptureTable from '../components/CaptureTable.vue'
import CaptureZoneList from '../components/CaptureZoneList.vue'
import TrendChart from '../components/TrendChart.vue'
import DiagnosisPanel from '../components/DiagnosisPanel.vue'
import { useDiagnosis } from '../composables/useDiagnosis'
import { severity } from '../utils/severity'
import CriteriaModal from '../components/CriteriaModal.vue'
import CriteriaEditor from '../components/CriteriaEditor.vue'
import { useCriteria } from '../composables/useCriteria'
import { useSession, homeHref } from '../composables/useSession'
import UserMenu from '../components/UserMenu.vue'
import AlertCenter from '../components/AlertCenter.vue'
import { useEvents } from '../utils/events'
import { buildReport, svgString } from '../utils/exporter'
import ReportOverlay from '../components/ReportOverlay.vue'
import { ZONES } from '../utils/iso10816'
import { acc, UNIT } from '../utils/units'

const d = inject('dash') // state กลางที่สร้างไว้ใน App.vue (reactive แล้ว) ใช้ร่วมกับหน้า Dashboard

// เปิดจากหน้า Dashboard ด้วยลิงก์ #/analyze?co=บริษัท&dv=รหัสเซนเซอร์ -> เลือกบริษัท/เซนเซอร์นั้นให้เลย
const applyRoute = async () => {
  const { co, dv } = route.query
  if (!co) return
  if (d.co !== co) await d.selectCompany(co)
  if (dv) { d.dt = 'ALL'; d.ma = 'ALL'; await nextTick(); d.se = dv; d.sel = null }
}
watch(() => route.query, applyRoute, { immediate: true, deep: true })
const fsUser = ref('') // sampling rate (Hz) ที่ผู้ใช้กรอกเอง (ใช้เฉพาะ capture ที่เลือกอยู่)
const DEFAULT_FS = 1000
const fsEff = computed(() => fsUser.value || d.curMeta?.sampleRate || DEFAULT_FS) // ค่าจริงจาก API มาก่อน ถ้าไม่มีใช้ที่ผู้ใช้กรอก
watch(() => d.cur && key(d.cur), () => { fsUser.value = '' })

// ---- รายการ Captures ด้านข้าง: กรองช่วงเวลาคร่าวๆ (นับย้อนจาก capture ล่าสุดที่แสดงอยู่) + เรียง ASC/DESC ----
const CAP_RANGES = [
  { v: 'ALL', label: 'ทั้งหมด' }, { v: 1, label: '1 ชม.ล่าสุด' }, { v: 6, label: '6 ชม.ล่าสุด' }, { v: 24, label: '24 ชม.ล่าสุด' },
  { v: 72, label: '3 วันล่าสุด' }, { v: 168, label: '7 วันล่าสุด' }, { v: 720, label: '30 วันล่าสุด' },
]
const capRange = ref('ALL'), capDesc = ref(true), capFilter = ref('ALL'), capZone = ref('ALL'), capGroup = ref(true)   // capFilter: ALL | FLAG (โมเดลธงผิดปกติ) | UNLABELED | LABELED
const capRows = computed(() => {
  const all = d.R   // เรียงเก่า -> ใหม่ อยู่แล้ว
  let out = all
  if (capRange.value !== 'ALL' && all.length) {
    const lim = Date.parse(all[all.length - 1].t) - capRange.value * 3600e3
    out = all.filter(r => Date.parse(r.t) >= lim)
  }
  if (capFilter.value !== 'ALL') out = out.filter(r => (capFilter.value === 'FLAG' ? !!dg.predOf(r)?.flag : capFilter.value === 'LABELED' ? !!dg.labelAt(r) : !dg.labelAt(r)))
  if (capZone.value !== 'ALL') out = out.filter(r => (zoneOf(r) || 'NONE') === capZone.value)   // ตัวกรองโซน (ฝั่ง label ใช้ capRows นี้ผ่าน rangeTimes)
  return capDesc.value ? out.slice().reverse() : out.slice()
})
const curLabel = computed(() => { const c = d.cur; if (!c) return ''; const n = d.deviceName(c.dv); return n ? `${n} — ${c.dv}` : c.dv })
// Baseline ของสเปกตรัม: จำต่อเซนเซอร์ในเบราว์เซอร์นี้ (localStorage) { รหัสอุปกรณ์: key ของ capture }
const BL = 'vg.baselines'
const baselines = reactive((() => { try { return JSON.parse(localStorage.getItem(BL)) || {} } catch { return {} } })())
watch(baselines, v => { try { localStorage.setItem(BL, JSON.stringify(v)) } catch { /* ไม่เป็นไร */ } }, { deep: true })
const baseline = computed(() => { const k = d.cur && baselines[d.cur.dv]; return k ? d.history.find(r => key(r) === k) || null : null })
const setBaseline = () => { if (d.cur) baselines[d.cur.dv] = key(d.cur) }
const firstBaseline = () => { if (d.cur && d.history.length) baselines[d.cur.dv] = key(d.history.reduce((a, r) => (r.t < a.t ? r : a))) }
const clearBaseline = () => { if (d.cur) delete baselines[d.cur.dv] }
// sample rate คนละค่า = แกนความถี่ไม่ตรงกัน เทียบกันไม่ได้
const baseWarn = computed(() => {
  const b = baseline.value; if (!b) return ''
  const sr = r => (d.metas[d.co] || {})[key(r)]?.sampleRate
  const x = sr(b), y = sr(d.cur)
  return typeof x === 'number' && typeof y === 'number' && x !== y ? `Baseline ใช้ sample rate ${x} Hz ต่างจาก capture นี้ (${y} Hz) — แกนความถี่ไม่ตรงกัน จึงไม่ซ้อนกราฟ` : ''
})
const calOpen = ref(false), dateBox = ref(null)
// เกณฑ์ (Criteria): เปิดดู / แก้ไข / เพิ่ม / ลบ -- เก็บบนเซิร์ฟเวอร์ต่อบริษัท (แก้ได้เฉพาะผู้มีสิทธิ์ criteria.edit)
const cr = reactive(useCriteria())
// ผลทำนายของโมเดล + label ผู้เชี่ยวชาญ (ต่อบริษัท) ; โหลดซ้ำเมื่อ ingest/retrain รอบใหม่เสร็จ (manifest.updated เปลี่ยน)
const dg = reactive(useDiagnosis())
watch(() => d.co, c => dg.setCompany(c), { immediate: true })
watch(() => d.updated, () => dg.reload())
// เวลาที่ให้เลือกในช่อง "ใช้กับหลาย capture (ช่วงเวลา)" = capture ของเซนเซอร์นี้ที่ผ่านตัวกรองรายการ Captures ด้านซ้าย (สถานะ/ช่วงเวลา)
// เช่น เลือก "ยังไม่มี label" -> ตัวเลือกจะเหลือเฉพาะ capture ที่ยังไม่ถูก label ; capture ที่เลือกอยู่ถูกใส่ไว้เสมอ
const rangeTimes = computed(() => {
  const c = d.cur; if (!c) return []
  const s = new Set(capRows.value.filter(r => r.dv === c.dv).map(r => r.t))
  s.add(c.t)
  return [...s]
})
const markOf = r => { const l = dg.labelAt(r); if (l) return { t: '✎ ' + l.cls, c: 'lab' }; return dg.predOf(r)?.flag ? { t: '⚠ ผิดปกติ', c: 'an' } : null }
const session = useSession()
watch(() => d.co, c => cr.setCompany(c), { immediate: true })   // เกณฑ์เป็นของบริษัทที่เลือกอยู่
const critOpen = ref(false), editOpen = ref(false), editTarget = ref(null)
const critLabel = computed(() => (cr.active ? `เกณฑ์ ${cr.active.title.replace(/\s*\(Standard\)\s*$/i, '')} (Criteria)` : '↺ กู้คืนเกณฑ์ ISO 10816-3'))
const openCrit = () => (cr.active ? (critOpen.value = true) : cr.canEdit && cr.reset()) // ไม่มีเกณฑ์เหลือ -> ปุ่มนี้กู้คืนค่าเริ่มต้น
const startAdd = () => { editTarget.value = null; editOpen.value = true }
const startEdit = () => { editTarget.value = cr.active; editOpen.value = true }
const onCritSave = obj => { if (editTarget.value) cr.update(editTarget.value.id, obj); else cr.add(obj); editOpen.value = false; critOpen.value = true }
const onCritDelete = id => { cr.remove(id); critOpen.value = false }

// โซน ISO ของ capture (ใช้ระบายสีจุดในรายการ captures) -- ไม่มีค่า velocity / ไม่รู้ Class = null
const zoneOf = r => severity(r, d.deviceOf(r.dv), cr.active)?.zone || null
// คลิกกราฟแนวโน้ม: ถ้า capture นั้นถูกตัวกรองวันที่ซ่อนอยู่ ให้เลิกกรองวันที่ก่อนแล้วจึงเลือก
const pickFromTrend = async k => {
  if (!d.R.some(r => key(r) === k)) { d.dt = 'ALL'; await nextTick() }
  d.sel = k
}
// รายงานสรุปรายเครื่อง: ข้อมูลเครื่อง + ผลล่าสุด + กราฟ FFT/แนวโน้ม (โทนสว่างสำหรับพิมพ์) + บันทึกเหตุการณ์
const evStore = useEvents()
const report = ref(null)
const makeReport = () => {
  const c = d.cur; if (!c) return
  const dev = d.curDevice, sp = dev?.specs || {}, a = dev?.apiNames || {}, sv = severity(c, dev, cr.active), n = c.rms?.length || 0
  const per = (name, arr, fmt) => arr ? [name, Array.from({ length: n }, (_, i) => `${'XYZ'[i] ?? i}: ${fmt(arr[i])}`).join('   ')] : null
  const svgs = [['.fft-card svg', 'สเปกตรัมความถี่ (FFT)'], ['.trend-card svg', 'แนวโน้มตามเวลา']]
    .map(([q, title]) => { const el = document.querySelector(q); return el ? { title, s: svgString(el, true).s } : null }).filter(Boolean)
  report.value = buildReport({
    title: curLabel.value, crumb: [d.co, a.machine, a.equipment].filter(Boolean).join(' › '),
    specs: [['Running Speed', sp.runningSpeed != null && sp.runningSpeed !== '' ? sp.runningSpeed + ' RPM' : ''], ['Rated Power', sp.ratedPower != null && sp.ratedPower !== '' ? sp.ratedPower + ' kW' : ''],
      ['Mounting', sp.mounting], ['Bearings', [sp.bearings, sp.bearingPosition].filter(Boolean).join(' · ')], ['Sensor', c.dv]],
    severityText: sv ? `Severity: ${sv.zone ? sv.zone + ' · ' + ZONES[sv.zone].name + ' — ' : ''}${sv.v.toFixed(2)} mm/s` : '',
    kpis: [['เวลา capture', c.t.replace('T', ' ')], per('Velocity RMS (mm/s)', c.vel, x => x?.toFixed(2)), per('RMS (' + UNIT + ')', c.rms, x => acc(x).toFixed(3)),
      per('Peak (' + UNIT + ')', c.peak, x => acc(x).toFixed(3)), per('Kurtosis', c.kurt, x => x?.toFixed(2)), ['Sample rate', d.curMeta?.sampleRate ? d.curMeta.sampleRate + ' Hz' : '']].filter(Boolean),
    events: evStore.of(c.dv), criteria: cr.active?.title, svgs,
  })
}
const pickDate = day => { d.selectDate(day); calOpen.value = false }
const away = e => { if (calOpen.value && dateBox.value && !e.composedPath().includes(dateBox.value)) calOpen.value = false }
onMounted(() => document.addEventListener('click', away))
onUnmounted(() => document.removeEventListener('click', away))
</script>

<style scoped>
.cap-ord.on { border-color: var(--acc); color: var(--acc); }
.cap-filters { flex: none; display: flex; gap: 6px; padding: 0 14px 8px; }
.cap-filters .cap-sel { flex: 1; min-width: 0; padding: 3px 6px; font-size: 11px; }
.sub-h { color: var(--mut); font: 400 12px var(--num); margin-left: 8px; }
.topbar { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 8px; }
.tb-r { display: flex; align-items: center; gap: 8px; }
.back { display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 12px 0 9px; font: 500 12px var(--sans); color: var(--fg); text-decoration: none; background: var(--card); border: 1px solid var(--ln); border-radius: 8px; transition: border-color .15s, color .15s, background .15s; }
.back .ar { color: var(--acc); font-size: 14px; line-height: 1; transition: transform .15s; }
.back:hover { color: var(--acc); border-color: var(--acc); background: var(--sel); }
.back:hover .ar { transform: translateX(-2px); }
.back:focus-visible { outline: 2px solid var(--acc); outline-offset: 2px; }
.crit-row { display: flex; gap: 6px; margin-top: 10px; }
.crit-btn { flex: 1; min-width: 0; text-align: left; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.crit-sm { flex: none; white-space: nowrap; }
</style>