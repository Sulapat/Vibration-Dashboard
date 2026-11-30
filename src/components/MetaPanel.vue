<template>
  <aside v-if="rec" class="mp card">
    <div class="hd"><b>Measurement</b><span>{{ rec.t.replace('T', ' ') }}</span></div>

    <section>
      <div class="big">
        <span class="lbl">Acceleration RMS</span>
        <div class="v">{{ f(acc(Math.max(...rec.rms))) }} <small>{{ UNIT }}</small></div>
        <span class="lbl">peak {{ f(acc(Math.max(...rec.peak)), 1) }} {{ UNIT }}</span>
      </div>
    </section>

    <section v-if="sev">
      <h3>Velocity RMS <small class="band">10–1000 Hz</small></h3>
      <div class="big">
        <div class="v">{{ f(sev.v) }} <small>mm/s</small>
          <span v-if="sev.zone" class="zc" :style="{ background: ZONE_COLOR[sev.zone] }" :title="ZONES[sev.zone].note">{{ sev.zone }} · {{ ZONES[sev.zone].name }}</span>
        </div>
        <span class="lbl">{{ sev.cls ? sev.cls.name + (sev.cls.short ? ' · ' + sev.cls.short : '') : 'ไม่พบ Class ที่ตรงกับเครื่องนี้ (ต้องมี Rated Power + Mounting)' }}</span>
      </div>
      <dl>
        <template v-for="(a, i) in rec.vel" :key="i">
          <dt>{{ NM[i] }}</dt>
          <dd>{{ f(a) }} <small>mm/s</small></dd>
        </template>
      </dl>
    </section>

    <section>
      <h3>Vibration (RMS · Peak)</h3>
      <dl>
        <template v-for="(a, i) in rec.rms" :key="i">
          <dt>{{ NM[i] }}</dt>
          <dd>{{ f(acc(a)) }} · {{ f(acc(rec.peak[i]), 1) }} pk <small>{{ UNIT }}</small></dd>
        </template>
      </dl>
    </section>

    <section v-for="g in groups" :key="g.title">
      <h3>{{ g.title }}</h3>
      <dl>
        <template v-for="r in g.rows" :key="r.k">
          <dt>{{ r.k }}</dt>
          <dd :class="{ warn: r.warn, file: r.file }" :title="r.title || ''">{{ r.v }}</dd>
        </template>
      </dl>
    </section>
    <div v-if="!groups.length" class="none">ยังไม่มีข้อมูล Capture/Device ของรายการนี้ — รัน pulling_meta.py แล้ว ingest.py</div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'
import { f } from '../utils/format'
import { NM } from '../utils/constants'
import { acc, UNIT } from '../utils/units'
import { ZONES } from '../utils/iso10816'
import { ZONE_COLOR, severity } from '../utils/severity'
const props = defineProps({ rec: Object, meta: Object, device: Object, criteria: Object })
const sev = computed(() => severity(props.rec, props.device, props.criteria))

const has = v => v !== undefined && v !== null && v !== ''
const n = (v, d = 0) => (typeof v === 'number' ? v.toLocaleString('en-US', { maximumFractionDigits: d }) : v)
// รหัส reset ของชิป (esp_reset_reason_t) -- ไม่รู้จัก = แสดงรหัสเดิม
const RESET = { 1: 'Power-on', 2: 'External pin', 3: 'Software', 4: 'Panic', 5: 'Interrupt WDT', 6: 'Task WDT', 7: 'Other WDT', 8: 'Deep-sleep wake', 9: 'Brownout', 10: 'SDIO' }
const MODE = { full: 'Full bandwidth' }
const every = s => (s % 3600 === 0 ? `${s / 3600} h` : s % 60 === 0 ? `${s / 60} min` : `${s} s`)

const groups = computed(() => {
  const m = props.meta || {}, d = props.device || {}, tl = d.telemetry || {}, cf = d.config || {}
  const dv = k => (has(m[k]) ? m[k] : tl[k])          // ค่า ณ ตอน capture ก่อน ถ้าไม่มีใช้ค่าล่าสุดของเซนเซอร์
  const row = (k, v, extra = {}) => (has(v) && v !== false ? { k, v, ...extra } : null)
  const sched = Array.isArray(cf.scheduleItems) ? cf.scheduleItems.join(', ') : cf.scheduleItems
  const bat = dv('battery')
  return [
    ['Capture', [
      row('Sample rate', has(m.sampleRate) && n(m.sampleRate) + ' Hz'),
      row('Capture mode', has(m.captureMode) && (MODE[m.captureMode] || m.captureMode)),
      row('Raw time', has(m.rawMs) && n(m.rawMs) + ' ms'),
      row('Interval', has(cf.interval) && every(cf.interval)),
      row('Schedule', sched),
      row('File', m.file, { file: true, title: m.file }),
    ]],
    ['Device', [
      row('Temperature', has(dv('temperature')) && n(dv('temperature'), 1) + ' °C'),
      row('Battery', has(bat) && n(bat, 1) + ' %', { warn: typeof bat === 'number' && bat < 20 }),
      row('Signal strength', has(dv('signal')) && n(dv('signal')) + ' dBm'),
      row('Energy used', has(dv('energyUsed')) && n(dv('energyUsed'), 1) + ' mAh'),
      row('Wakes', has(dv('wakes')) && n(dv('wakes'))),
      row('Sensor life', has(dv('sensorLife')) && n(dv('sensorLife')) + ' d'),
      row('Firmware', dv('firmware')),
      row('Last reset', has(dv('lastReset')) && (RESET[dv('lastReset')] || dv('lastReset'))),
    ]],
  ].map(([title, rows]) => ({ title, rows: rows.filter(Boolean) })).filter(g => g.rows.length)
})
</script>

<style scoped>
.mp { padding: 0; margin: 0; align-self: start; font-size: 12px; overflow: hidden; }
.mp section { padding: 10px 14px; border-top: 1px solid var(--ln); }
.hd { display: flex; justify-content: space-between; align-items: baseline; padding: 10px 14px; }
.hd span { color: var(--mut); font: 11px var(--num); }
.lbl { color: var(--mut); font-size: 11px; }
.v { font: 600 30px var(--num); line-height: 1.2; }
.v small { font-size: 12px; color: var(--mut); font-weight: 400; }
h3 { font: 600 13px var(--sans); margin: 0 0 8px; }
dl { display: grid; grid-template-columns: auto 1fr; gap: 5px 12px; margin: 0; }
dt { color: var(--mut); }
dd { margin: 0; text-align: right; font: 12px var(--num); }
dd small { color: var(--mut); font-size: 11px; }
dd.warn { color: var(--warn); font-weight: 600; }
dd.file { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 10px; max-width: 150px; justify-self: end; }
.band { color: var(--mut); font: 400 11px var(--num); margin-left: 6px; }
.zc { display: inline-block; vertical-align: middle; margin-left: 10px; padding: 2px 8px; border-radius: 5px; color: #1a1a1a; font: 700 11px var(--sans); }
.none { color: var(--mut); padding: 10px 14px; border-top: 1px solid var(--ln); }
</style>
