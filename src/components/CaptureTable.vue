<template>
  <div class="sc" :class="{ compact }">
    <table>
      <thead>
        <tr v-if="compact"><th>เวลา</th><th>sensor</th></tr>
        <tr v-else>
          <th>เวลา</th><th v-if="showMeta">เครื่องจักร</th><th v-if="showMeta">มอเตอร์ / ตำแหน่ง</th><th>sensor</th>
          <th>RMS X ({{ UNIT }})</th><th>Y</th><th>Z</th><th>Peak ({{ UNIT }})</th><th>Kurt</th>
        </tr>
      </thead>
      <tbody>
        <!-- แบบ sidebar: เวลา + sensor (รายละเอียด RMS/Peak/Kurt ดูได้ตอนชี้เมาส์) -->
        <template v-if="compact">
          <tr v-for="it in view" :key="it.k" class="z" :class="{ on: it.k === selected }" :style="{ '--zc': it.c }" :title="tip(it.r)" @click="$emit('select', it.k)">
            <td><i class="dot" :class="{ bad: !it.z && isBad(it.r) }" :style="it.z ? { background: ZONE_COLOR[it.z] } : null"></i>{{ it.r.t.replace('T', ' ') }}</td>
            <td class="dv">{{ it.r.dv }}<div v-if="it.meta" class="mt">{{ it.meta }}</div><div v-if="it.m" class="mk" :class="it.m.c">{{ it.m.t }}</div></td>
          </tr>
          <tr v-if="rows.length > view.length" class="more"><td colspan="2"><button type="button" @click.stop="more">แสดงเพิ่ม {{ Math.min(PAGE, rows.length - view.length) }} รายการ (เหลือ {{ rows.length - view.length }})</button></td></tr>
        </template>
        <template v-else>
          <tr v-for="r in rows" :key="key(r)" :class="{ on: key(r) === selected }" @click="$emit('select', key(r))">
            <td>{{ r.t.replace('T', ' ') }}</td>
            <td v-if="showMeta">{{ info(r.dv).machine || '—' }}</td>
            <td v-if="showMeta">{{ [info(r.dv).motor, info(r.dv).position].filter(Boolean).join(' · ') || '—' }}</td>
            <td class="dv">{{ r.dv }}</td>
            <td v-for="(v, i) in r.rms" :key="i">{{ f(acc(v)) }}</td>
            <td :class="{ bad: isBad(r) }">{{ f(acc(Math.max(...r.peak)), 1) }}</td>
            <td>{{ f(Math.max(...r.kurt), 0) }}</td>
          </tr>
        </template>
      </tbody>
    </table>
  </div>
</template>

<script>
import { ref, computed, watch } from 'vue'
import { f, key } from '../utils/format'
import { acc, UNIT } from '../utils/units'
import { ZONE_COLOR } from '../utils/severity'
export default {
  props: { rows: Array, selected: String, peakMax: Number, zoneOf: { type: Function, default: () => null }, info: { type: Function, default: () => ({}) }, showMeta: Boolean, compact: Boolean, mark: { type: Function, default: () => null } },
  emits: ['select'],
  setup(props) {
    const isBad = r => Math.max(...r.peak) > props.peakMax * 0.5
    // สีของแถว (ใช้ไล่เฉดพื้นหลังให้แยกสถานะได้ง่ายกว่าดูแค่จุด)
    const rowColor = r => props.zoneOf(r) ? ZONE_COLOR[props.zoneOf(r)] : (isBad(r) ? 'var(--warn)' : 'var(--ok)')
    const meta = r => { const i = props.info(r.dv); return [i.machine, i.motor, i.position].filter(Boolean).join(' · ') }
    const tip = r => (r.vel ? `Velocity X/Y/Z: ${r.vel.map(v => f(v)).join(' / ')} mm/s${props.zoneOf(r) ? ' · Zone ' + props.zoneOf(r) : ''}\n` : '') + `RMS X/Y/Z: ${r.rms.map(v => f(acc(v))).join(' / ')} ${UNIT}\nPeak: ${f(acc(Math.max(...r.peak)), 1)} ${UNIT}\nKurt: ${f(Math.max(...r.kurt), 0)}`
    // แบบ sidebar (compact): แสดงทีละ PAGE แถว -- เดิมเรนเดอร์ทุกแถว และเรียก mark()/zoneOf() หลายรอบต่อแถว (labelAt วนทุก label) จึงค้างเมื่อมีหลายพันรายการ
    const PAGE = 100
    const limit = ref(PAGE)
    watch(() => props.rows, () => { limit.value = PAGE })               // เปลี่ยนตัวกรอง/การเรียง -> เริ่มที่หน้าแรกใหม่
    const view = computed(() => {
      const rows = props.rows || []
      let n = limit.value
      if (props.selected != null) { const i = rows.findIndex(r => key(r) === props.selected); if (i >= n && i < 500) n = i + 1 }   // capture ที่เลือกอยู่ (ถ้าไม่ลึกเกินไป) ต้องเห็นเสมอ
      return rows.slice(0, n).map(r => { const z = props.zoneOf(r) || null; return { r, k: key(r), z, c: z ? ZONE_COLOR[z] : (isBad(r) ? 'var(--warn)' : 'var(--ok)'), m: props.mark(r), meta: props.showMeta ? meta(r) : '' } })
    })
    const more = () => { limit.value += PAGE }
    return { f, key, acc, UNIT, ZONE_COLOR, isBad, rowColor, meta, tip, view, more, PAGE }
  },
}
</script>

<style scoped>
tr { cursor: pointer; }
.dv { font-size: 11px; color: var(--mut); white-space: nowrap; }
.dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: var(--ok); margin-right: 9px; }
.dot.bad { background: var(--warn); }
/* พื้นหลังแถว: ไล่เฉดจากสีสถานะด้านซ้าย → จางหายไปทางขวา */
tr.z { background-image: linear-gradient(90deg, color-mix(in srgb, var(--zc) 26%, transparent) 0%, color-mix(in srgb, var(--zc) 10%, transparent) 55%, color-mix(in srgb, var(--zc) 2%, transparent) 100%); }
tr.z:hover { background-image: linear-gradient(90deg, color-mix(in srgb, var(--zc) 38%, transparent) 0%, color-mix(in srgb, var(--zc) 16%, transparent) 55%, color-mix(in srgb, var(--zc) 5%, transparent) 100%); }
/* แถวที่เลือก: ยังเห็นสีสถานะ แต่เสริมขอบซ้ายและเฉดฟ้า */
tr.z.on td:first-child { box-shadow: inset 3px 0 0 var(--acc); }
.mk { font: 600 10px var(--sans); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 170px; margin-top: 1px; }
.mk.lab { color: var(--ok); }
.mk.an { color: var(--warn); }
.mt { font-size: 10px; opacity: 0.8; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.compact .mt { max-width: 170px; }
.compact td:last-child, .compact th:last-child { text-align: right; }
tr.more { cursor: default; }
tr.more td { text-align: center !important; padding: 8px 6px; }
tr.more button { cursor: pointer; background: transparent; border: 1px solid var(--ln); border-radius: 6px; padding: 4px 12px; color: var(--acc); font: 600 12px var(--sans); }
tr.more button:hover { border-color: var(--acc); }
</style>