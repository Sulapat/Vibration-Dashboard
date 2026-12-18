<template>
  <div>
    <div v-if="loading" class="sub">กำลังโหลดข้อมูลทุกบริษัท… ({{ loaded }}/{{ companies.length }})</div>
    <div class="grid" style="margin:0 0 12px">
      <div v-for="z in ZS" :key="z" class="k">
        <b :style="{ color: ZONE_COLOR[z] }">{{ count[z] }}</b><span>Zone {{ z }} · {{ ZONES[z].name }}</span></div>
      <div class="k"><b>{{ count.none }}</b><span>ยังไม่รู้โซน</span></div>
      <div class="k"><b :class="{ bad: count.stale }">{{ count.stale }}</b><span>ไม่ส่งข้อมูลเกินกำหนด</span></div>
    </div>

    <div>
      <div class="bar">
        <span class="rl">บริษัท</span>
        <select class="sel" v-model="co"><option value="">ทั้งหมด ({{ all.length }})</option>
          <option v-for="c in companies" :key="c.name" :value="c.name">{{ c.name }}</option></select>
        <span class="rl" style="margin-left:10px">กรอง</span>
        <button v-for="f in FILTERS" :key="f.id" class="chip" :class="{ on: flt === f.id }" :style="{ '--c': f.c }" @click="flt = flt === f.id ? '' : f.id">
          <i class="dot"></i>{{ f.label }} <em>{{ count[f.id] }}</em></button>
        <span class="n">แสดง {{ shown.length }} เครื่อง</span>
      </div>

      <div class="sc">
        <table>
          <thead><tr>
            <th v-for="c in COLS" :key="c.id" :class="{ s: c.sort, l: c.left }" @click="c.sort && setSort(c.id)">
              {{ c.label }}<span v-if="sort.id === c.id" class="ar">{{ sort.dir > 0 ? '▲' : '▼' }}</span></th>
          </tr></thead>
          <tbody>
            <tr v-for="r in shown" :key="r.id" class="rw" :class="{ dead: r.stale === 2 }" @click="$emit('open', r)">
              <td class="l"><i class="st" :style="{ background: r.zone ? ZONE_COLOR[r.zone] : 'transparent', borderColor: r.zone ? ZONE_COLOR[r.zone] : 'var(--mut)' }"></i>
                <b v-if="r.zone" :style="{ color: ZONE_COLOR[r.zone] }">{{ r.zone }}</b><span v-else class="m">—</span></td>
              <td class="l">{{ r.co }}</td>
              <td class="l nm">{{ nameOf(r) || '—' }}<div class="m">{{ r.dv }}</div></td>
              <td v-for="i in 3" :key="i" class="hm" :style="cell(r, i - 1)">{{ r.vel ? f(r.vel[i - 1]) : '—' }}</td>
              <td><b>{{ r.v !== null ? f(r.v) : (r.acc !== null ? f(r.acc) : '—') }}</b><span class="m"> {{ r.v !== null ? 'mm/s' : (r.acc !== null ? UNIT : '') }}</span></td>
              <td :class="'tr ' + (r.trend && r.trend.dir)" :title="r.trend ? `เทียบ ${TREND_DAYS} วันล่าสุดกับ ${TREND_DAYS} วันก่อนหน้า` : `ข้อมูลไม่พอ (ต้องมี ≥3 capture ในแต่ละช่วง ${TREND_DAYS} วัน)`">
                <template v-if="r.trend">{{ { up: '▲', down: '▼', flat: '►' }[r.trend.dir] }} {{ (r.trend.pct > 0 ? '+' : '') + Math.round(r.trend.pct * 100) }}%</template><span v-else class="m">—</span></td>
              <td :class="kc(r.kurt)">{{ r.kurt !== null ? r.kurt.toFixed(1) : '—' }}</td>
              <td>{{ r.temp !== null ? r.temp.toFixed(1) + ' °C' : '—' }}</td>
              <td class="m">{{ r.last ? r.last.t.replace('T', ' ').slice(5, 16) : '—' }}</td>
              <td :class="['dy', 's' + r.stale]">{{ daysText(r.days) }}</td>
            </tr>
            <tr v-if="!shown.length"><td colspan="11" class="empty">ไม่มีเซนเซอร์ที่ตรงกับตัวกรอง</td></tr>
          </tbody>
        </table>
      </div>
      <div class="cap">เรียงตามความน่ากังวลเป็นค่าเริ่มต้น (Zone D → C → ไม่ส่งข้อมูลนาน → B → A) · ช่อง X/Y/Z สีตามโซนของแต่ละแกน · คลิกแถวเพื่อเปิดรายละเอียด · "ไม่ส่งข้อมูล" เกินกำหนด = นานกว่า 3 เท่าของรอบวัด (อย่างน้อย 1 วัน)</div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { ZONES } from '../utils/iso10816'
import { ZONE_COLOR } from '../utils/severity'
import { UNIT } from '../utils/units'
import { buildFleet, nameOf, daysText, ZONE_RANK, TREND_DAYS } from '../utils/fleet'

const props = defineProps({ companies: Array, cache: Object, metas: Object, criteria: Object, loading: Boolean })
defineEmits(['open'])
const ZS = ['D', 'C', 'B', 'A']
const f = v => (v >= 100 ? v.toFixed(0) : v.toFixed(2))
const co = ref(''), flt = ref(''), sort = reactive({ id: 'concern', dir: -1 })

const all = computed(() => buildFleet({ companies: props.companies, cache: props.cache, metas: props.metas }, props.criteria))
const loaded = computed(() => (props.companies || []).filter(c => props.cache[c.name]).length)
const inCo = computed(() => all.value.filter(r => !co.value || r.co === co.value))
const count = computed(() => {
  const n = { A: 0, B: 0, C: 0, D: 0, none: 0, stale: 0 }
  inCo.value.forEach(r => { r.zone ? n[r.zone]++ : n.none++; if (r.stale === 2) n.stale++ })
  return n
})
const FILTERS = [
  ...ZS.map(z => ({ id: z, label: 'Zone ' + z, c: ZONE_COLOR[z] })),
  { id: 'none', label: 'ไม่รู้โซน', c: 'var(--mut)' },
  { id: 'stale', label: 'เงียบ', c: 'var(--warn)' },
]
const match = r => !flt.value || (flt.value === 'none' ? !r.zone : flt.value === 'stale' ? r.stale === 2 : r.zone === flt.value)

const COLS = [
  { id: 'concern', label: 'โซน', sort: true, left: true, get: r => r.concern },
  { id: 'co', label: 'บริษัท', sort: true, left: true, get: r => r.co },
  { id: 'name', label: 'เครื่องจักร / เซนเซอร์', sort: true, left: true, get: r => nameOf(r) || r.dv },
  { id: 'x', label: 'X mm/s', get: r => r.vel?.[0] }, { id: 'y', label: 'Y mm/s', get: r => r.vel?.[1] }, { id: 'z', label: 'Z mm/s', get: r => r.vel?.[2] },
  { id: 'v', label: 'สูงสุด', sort: true, get: r => r.v ?? r.acc },
  { id: 'trend', label: `แนวโน้ม ${TREND_DAYS} วัน`, sort: true, get: r => r.trend?.pct },
  { id: 'kurt', label: 'Kurtosis', sort: true, get: r => r.kurt },
  { id: 'temp', label: 'อุณหภูมิ', sort: true, get: r => r.temp },
  { id: 'last', label: 'ล่าสุด', sort: true, get: r => r.last?.t },
  { id: 'days', label: 'ไม่ส่งข้อมูล', sort: true, get: r => r.days ?? Infinity },
]
const setSort = id => { if (sort.id === id) sort.dir = -sort.dir; else { sort.id = id; sort.dir = ['co', 'name'].includes(id) ? 1 : -1 } }
const shown = computed(() => {
  const g = COLS.find(c => c.id === sort.id).get, d = sort.dir
  const cmp = (a, b) => { const x = g(a), y = g(b); if (x == null) return y == null ? 0 : 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y, 'th') : x - y) * d }
  return inCo.value.filter(match).sort((a, b) => cmp(a, b) || (b.v ?? 0) - (a.v ?? 0))
})

// สีช่องความเร็วต่อแกน (heatmap ตามโซน)
const cell = (r, i) => { const z = r.zones?.[i]; return z ? { background: `color-mix(in srgb, ${ZONE_COLOR[z]} 24%, transparent)`, color: 'var(--fg)', boxShadow: `inset 3px 0 0 ${ZONE_COLOR[z]}` } : null }
const kc = k => ['k', k !== null && k >= 5 ? 'hi' : k !== null && k >= 4 ? 'md' : ''].join(' ')   // kurtosis ≥4 เฝ้าดู, ≥5 ผิดปกติ
</script>

<style scoped>
.bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: 10px; }
.rl { font: 500 12px var(--sans); color: var(--mut); margin-right: 2px; }
.bar .sel { min-width: 0; }
.n { margin-left: auto; font: 11px var(--num); color: var(--mut); }
.sc { max-height: 380px; }
th { z-index: 2; box-shadow: inset 0 -1px 0 var(--ln); }
th.s { cursor: pointer; user-select: none; }
th.s:hover { color: var(--fg); }
th.l, td.l { text-align: left; }
.ar { margin-left: 4px; font-size: 9px; color: var(--acc); }
tr.rw { cursor: pointer; }
tr.rw:hover td { background: var(--sel); }
tr.dead td:not(.hm) { color: var(--mut); }
.st { display: inline-block; width: 9px; height: 9px; border-radius: 50%; border: 1.5px solid; box-sizing: border-box; margin-right: 6px; }
.nm { white-space: normal; min-width: 150px; }
.m { color: var(--mut); font-size: 11px; }
.hm { min-width: 62px; }
.tr.up { color: var(--warn); font-weight: 600; }
.tr.down { color: var(--ok); }
.tr.flat { color: var(--mut); }
.k.hi { color: var(--warn); font-weight: 600; }
.k.md { color: #e0a800; }
.dy.s1 { color: #f97316; }
.dy.s2 { color: var(--warn); font-weight: 600; }
.cap { font: 12px var(--num); color: var(--mut); margin: 10px 0 0; }
</style>
