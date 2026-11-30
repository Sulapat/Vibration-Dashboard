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
          <tr v-for="r in rows" :key="key(r)" :class="{ on: key(r) === selected }" :title="tip(r)" @click="$emit('select', key(r))">
            <td><i class="dot" :class="{ bad: !zoneOf(r) && isBad(r) }" :style="zoneOf(r) ? { background: ZONE_COLOR[zoneOf(r)] } : null"></i>{{ r.t.replace('T', ' ') }}</td>
            <td class="dv">{{ r.dv }}<div v-if="showMeta && meta(r)" class="mt">{{ meta(r) }}</div><div v-if="mark(r)" class="mk" :class="mark(r).c">{{ mark(r).t }}</div></td>
          </tr>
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
import { f, key } from '../utils/format'
import { acc, UNIT } from '../utils/units'
import { ZONE_COLOR } from '../utils/severity'
export default {
  props: { rows: Array, selected: String, peakMax: Number, zoneOf: { type: Function, default: () => null }, info: { type: Function, default: () => ({}) }, showMeta: Boolean, compact: Boolean, mark: { type: Function, default: () => null } },
  emits: ['select'],
  setup(props) {
    const isBad = r => Math.max(...r.peak) > props.peakMax * 0.5
    const meta = r => { const i = props.info(r.dv); return [i.machine, i.motor, i.position].filter(Boolean).join(' · ') }
    const tip = r => (r.vel ? `Velocity X/Y/Z: ${r.vel.map(v => f(v)).join(' / ')} mm/s${props.zoneOf(r) ? ' · Zone ' + props.zoneOf(r) : ''}\n` : '') + `RMS X/Y/Z: ${r.rms.map(v => f(acc(v))).join(' / ')} ${UNIT}\nPeak: ${f(acc(Math.max(...r.peak)), 1)} ${UNIT}\nKurt: ${f(Math.max(...r.kurt), 0)}`
    return { f, key, acc, UNIT, ZONE_COLOR, isBad, meta, tip }
  },
}
</script>

<style scoped>
tr { cursor: pointer; }
.dv { font-size: 11px; color: var(--mut); white-space: nowrap; }
.dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: var(--ok); margin-right: 9px; }
.dot.bad { background: var(--warn); }
.mk { font: 600 10px var(--sans); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 170px; margin-top: 1px; }
.mk.lab { color: var(--ok); }
.mk.an { color: var(--warn); }
.mt { font-size: 10px; opacity: 0.8; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.compact .mt { max-width: 170px; }
.compact td:last-child, .compact th:last-child { text-align: right; }
</style>