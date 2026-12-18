<template>
  <!-- class "sc" = ใช้กรอบเลื่อนของ .side-list เดิม (main.css) ; ไม่ใช้ตาราง จึงไม่มีปัญหาคอลัมน์ล้นขอบ -->
  <div class="sc cz">
    <!-- สรุปตามสี: แถบสัดส่วน + ชิปกดกาง/พับแต่ละโซน -->
    <div v-if="total" class="cz-sum">
      <div class="cz-bar" title="สัดส่วน capture ตามโซน">
        <i v-for="g in groups" :key="g.z" :style="{ flex: g.rows.length, background: g.color }"></i>
      </div>
      <div class="cz-chips">
        <button v-for="g in groups" :key="g.z" type="button" class="cz-chip" :class="{ off: !isOpen(g) }" :style="{ '--zc': g.color }" :title="g.title" @click="toggle(g)">
          <b>{{ g.z || '?' }}</b><span>{{ g.rows.length }}</span>
        </button>
      </div>
    </div>

    <section v-for="g in groups" :key="g.z" class="cz-grp" :style="{ '--zc': g.color }">
      <button type="button" class="cz-gh" :aria-expanded="isOpen(g)" @click="toggle(g)">
        <span class="cz-badge">{{ g.z || '?' }}</span>
        <span class="cz-name">{{ g.name }}</span>
        <span class="cz-n">{{ g.rows.length }}</span>
        <span class="cz-chev" :class="{ open: isOpen(g) }">›</span>
      </button>

      <ul v-if="isOpen(g)" class="cz-list">
        <li v-for="it in visible(g)" :key="it.k" class="cz-item" :class="{ on: it.k === selected }" :style="{ '--zc': it.c }" :title="tip(it.r)" @click="$emit('select', it.k)">
          <div class="cz-l1"><span class="cz-t">{{ it.r.t.replace('T', ' ') }}</span><span class="cz-dv">{{ it.r.dv }}</span></div>
          <div v-if="it.meta || it.m" class="cz-l2">
            <span class="cz-mt">{{ it.meta }}</span>
            <span v-if="it.m" class="cz-mk" :class="it.m.c">{{ it.m.t }}</span>
          </div>
        </li>
        <li v-if="g.rows.length > shown(g)" class="cz-more">
          <button type="button" @click="more(g)">แสดงเพิ่ม {{ Math.min(STEP, g.rows.length - shown(g)) }} รายการ <small>(เหลือ {{ g.rows.length - shown(g) }})</small></button>
        </li>
      </ul>
    </section>

    <div v-if="!total" class="cz-empty">ไม่มี capture ตามตัวกรองนี้</div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { f, key } from '../utils/format'
import { acc, UNIT } from '../utils/units'
import { ZONE_COLOR } from '../utils/severity'
import { ZONES } from '../utils/iso10816'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  selected: String,
  peakMax: Number,
  zoneOf: { type: Function, default: () => null },
  info: { type: Function, default: () => ({}) },
  showMeta: Boolean,
  mark: { type: Function, default: () => null },
})
defineEmits(['select'])

const STEP = 100                       // แสดงทีละกี่แถวต่อกลุ่ม (กัน DOM หนักเมื่อมีเป็นพันรายการ)
const ORDER = ['D', 'C', 'B', 'A', '']  // รุนแรงสุดก่อน
const touched = ref({})                          // z -> true/false = ผู้ใช้กดกาง/พับเอง (มีผลเหนือค่าเริ่มต้น)
const DEFAULT_COLLAPSED = ['A', 'B', '']         // ค่าเริ่มต้น: D กับ C กาง, A/B/ไม่ทราบโซน พับ -- ยกเว้นเมื่อเหลือกลุ่มเดียว (เช่น กรองโซนไว้) ต้องกางเสมอ ไม่งั้นรายการว่าง
const limits = ref({})

const isBad = r => Math.max(...r.peak) > props.peakMax * 0.5
const rowColor = r => (props.zoneOf(r) ? ZONE_COLOR[props.zoneOf(r)] : isBad(r) ? 'var(--warn)' : 'var(--ok)')
const meta = r => { const i = props.info(r.dv); return [i.machine, i.motor, i.position].filter(Boolean).join(' · ') }
const tip = r => (r.vel ? `Velocity X/Y/Z: ${r.vel.map(v => f(v)).join(' / ')} mm/s${props.zoneOf(r) ? ' · Zone ' + props.zoneOf(r) : ''}\n` : '')
  + `RMS X/Y/Z: ${r.rms.map(v => f(acc(v))).join(' / ')} ${UNIT}\nPeak: ${f(acc(Math.max(...r.peak)), 1)} ${UNIT}\nKurt: ${f(Math.max(...r.kurt), 0)}`

// แบ่งกลุ่มตามโซน -- ลำดับเวลาภายในกลุ่มคงตามที่เรียงมา (ASC/DESC)
const groups = computed(() => {
  const by = {}
  for (const r of props.rows) { const z = props.zoneOf(r) || ''; (by[z] = by[z] || []).push(r) }
  return ORDER.filter(z => by[z]).map(z => ({
    z, rows: by[z],
    color: z ? ZONE_COLOR[z] : 'var(--mut)',
    name: z ? ZONES[z].name : 'ไม่ทราบโซน',
    title: z ? `Zone ${z} · ${ZONES[z].name} — ${ZONES[z].note}` : 'ยังตัดสินโซนไม่ได้',
  }))
})
const total = computed(() => props.rows.length)

const hasSel = g => props.selected != null && g.rows.some(r => key(r) === props.selected)
const dflt = g => groups.value.length === 1 || !DEFAULT_COLLAPSED.includes(g.z)
const isOpen = g => hasSel(g) || (g.z in touched.value ? touched.value[g.z] : dflt(g))    // กลุ่มที่มี capture ที่เลือกอยู่ กางเสมอ
const toggle = g => { touched.value = { ...touched.value, [g.z]: !isOpen(g) } }

// จำนวนแถวที่แสดง: ตามที่กด "แสดงเพิ่ม" แต่ต้องครอบคลุม capture ที่เลือกอยู่เสมอ
const shown = g => {
  const base = limits.value[g.z] || STEP
  const i = props.selected != null ? g.rows.findIndex(r => key(r) === props.selected) : -1
  return Math.min(g.rows.length, Math.max(base, i >= 0 && i < 500 ? i + 1 : 0))   // ไม่ขยายไปหา capture ที่อยู่ลึกเกิน 500 (กันเรนเดอร์เป็นพันแถว)
}
const visible = g => g.rows.slice(0, shown(g)).map(r => ({ r, k: key(r), c: rowColor(r), m: props.mark(r), meta: props.showMeta ? meta(r) : '' }))   // mark() เรียกครั้งเดียวต่อแถว (เดิมเรียก 3-4 ครั้ง)
const more = g => { limits.value = { ...limits.value, [g.z]: shown(g) + STEP } }
</script>

<style scoped>
.cz { font-family: var(--sans); }

/* ── สรุปตามสี ── */
.cz-sum { padding: 4px 2px 10px; }
.cz-bar { display: flex; height: 6px; border-radius: 3px; overflow: hidden; background: var(--ln); gap: 1px; }
.cz-bar i { display: block; min-width: 3px; }
.cz-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.cz-chip { display: inline-flex; align-items: center; gap: 6px; padding: 3px 9px 3px 4px; border-radius: 999px; cursor: pointer;
  font: 600 11px var(--sans); color: var(--fg); background: color-mix(in srgb, var(--zc) 16%, transparent); border: 1px solid color-mix(in srgb, var(--zc) 50%, transparent); }
.cz-chip b { display: inline-grid; place-items: center; width: 18px; height: 18px; border-radius: 50%; background: var(--zc); color: #0b1218; font-size: 11px; }
.cz-chip span { font: 600 11px var(--num); }
.cz-chip.off { background: transparent; opacity: .6; }
.cz-chip:hover { opacity: 1; }

/* ── กลุ่มโซน ── */
.cz-grp { margin-bottom: 8px; border-radius: 8px; overflow: hidden; border: 1px solid color-mix(in srgb, var(--zc) 35%, var(--ln)); }
.cz-gh { display: flex; align-items: center; gap: 10px; width: 100%; padding: 8px 10px; cursor: pointer; text-align: left;
  color: var(--fg); font: 600 13px var(--sans); background: color-mix(in srgb, var(--zc) 16%, transparent); border: 0; border-left: 4px solid var(--zc); }
.cz-gh:hover { background: color-mix(in srgb, var(--zc) 26%, transparent); }
.cz-badge { flex: none; display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 6px; background: var(--zc); color: #0b1218; font: 700 12px var(--sans); }
.cz-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cz-n { flex: none; font: 600 12px var(--num); opacity: .85; }
.cz-chev { flex: none; width: 12px; text-align: center; font-size: 16px; line-height: 1; color: var(--mut); transition: transform .12s; }
.cz-chev.open { transform: rotate(90deg); }

/* ── แถว capture ── */
.cz-list { list-style: none; margin: 0; padding: 0; }
.cz-item { cursor: pointer; padding: 7px 10px 7px 14px; border-left: 4px solid var(--zc); border-top: 1px solid color-mix(in srgb, var(--ln) 70%, transparent);
  background-image: linear-gradient(90deg, color-mix(in srgb, var(--zc) 20%, transparent) 0%, color-mix(in srgb, var(--zc) 6%, transparent) 60%, transparent 100%); }
.cz-item:hover { background-image: linear-gradient(90deg, color-mix(in srgb, var(--zc) 32%, transparent) 0%, color-mix(in srgb, var(--zc) 12%, transparent) 60%, color-mix(in srgb, var(--zc) 3%, transparent) 100%); }
.cz-item.on { box-shadow: inset 3px 0 0 var(--acc); background-color: var(--sel); }
.cz-l1, .cz-l2 { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; min-width: 0; }
.cz-t { flex: none; font: 500 12px var(--num); font-variant-numeric: tabular-nums; }
.cz-dv { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font: 400 11px var(--num); color: var(--mut); }
.cz-l2 { margin-top: 2px; }
.cz-mt { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 10px; color: var(--mut); }
.cz-mk { flex: none; max-width: 60%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font: 600 10px var(--sans); margin-left: auto; }
.cz-mk.lab { color: var(--ok); }
.cz-mk.an { color: var(--warn); }

.cz-more { padding: 6px 10px; border-top: 1px solid color-mix(in srgb, var(--ln) 70%, transparent); text-align: center; }
.cz-more button { cursor: pointer; background: transparent; border: 1px solid var(--ln); border-radius: 6px; padding: 4px 12px; color: var(--acc); font: 600 12px var(--sans); }
.cz-more button:hover { border-color: var(--acc); }
.cz-more small { color: var(--mut); font-weight: 400; }
.cz-empty { padding: 20px 8px; text-align: center; color: var(--mut); font-size: 12px; }
</style>