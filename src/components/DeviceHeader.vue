<template>
  <div v-if="rec" class="dh">
    <div class="id">
      <div v-if="crumb" class="crumb">{{ crumb }}</div>
      <div class="chip">{{ rec.dv }}</div>
    </div>
    <div v-for="i in items" :key="i.k" class="it"><span>{{ i.k }}</span><b :style="i.c ? { color: i.c } : null">{{ i.v }}</b></div>
    <button class="rep" title="สร้างรายงานสรุปของเซนเซอร์นี้ (พิมพ์/บันทึก PDF ได้)" @click="$emit('report')">🖨 รายงาน</button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { ZONES } from '../utils/iso10816'
import { ZONE_COLOR, severity } from '../utils/severity'
const emit = defineEmits(['report'])
const props = defineProps({ device: Object, rec: Object, criteria: Object, label: { type: String, default: '' } })
const has = v => v !== undefined && v !== null && v !== ''
const crumb = computed(() => {
  const a = props.device?.apiNames || {}
  return [a.machine, a.equipment].filter(Boolean).join(' › ') || props.label
})
const items = computed(() => {
  const sp = props.device?.specs || {}
  const sv = severity(props.rec, props.device, props.criteria)
  return [
    ['Running Speed', has(sp.runningSpeed) && sp.runningSpeed + ' RPM'],
    ['Rated Power', has(sp.ratedPower) && sp.ratedPower + ' kW'],
    ['Mounting', sp.mounting],
    ['Axes', props.rec?.rms?.length ? props.rec.rms.length + '-Axis' : ''],
    ['Severity', sv?.zone && `${sv.zone} · ${ZONES[sv.zone].name} (${sv.v.toFixed(2)} mm/s)`],
    ['Bearings', has(sp.bearings) && [sp.bearings, sp.bearingPosition].filter(has).join(' · ')],
  ].filter(([, v]) => has(v) && v !== false).map(([k, v]) => ({ k, v, c: k === 'Severity' ? ZONE_COLOR[sv.zone] : '' }))
})
</script>

<style scoped>
.dh { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 26px; padding: 12px 18px; background: var(--card); border: 1px solid var(--ln); border-radius: var(--r); margin: 14px 0; }
.crumb { color: var(--mut); font-size: 11px; margin-bottom: 3px; }
.chip { display: inline-block; font: 600 12px var(--num); padding: 2px 9px; border: 1px solid var(--ln); border-radius: 5px; background: var(--bg); }
.rep { margin-left: auto; font: 500 12px var(--sans); background: var(--card); color: var(--fg); border: 1px solid var(--ln); border-radius: 6px; padding: 6px 12px; cursor: pointer; }
.rep:hover { border-color: var(--acc); }
.it span { display: block; color: var(--mut); font-size: 11px; }
.it b { font: 600 14px var(--num); }
</style>
