<template>
  <div class="kp">
    <div class="c">
      <span class="t">Fleet health</span>
      <b class="v">{{ kpi.score ?? '—' }}</b>
      <div class="bd"><ZoneBadge v-if="kpi.grade" :zone="kpi.grade" /></div>
      <span class="d">{{ kpi.scored }} / {{ kpi.machines }} machines scored</span>
    </div>
    <div class="c">
      <span class="t">Needs attention <i class="ar" aria-hidden="true">→</i></span>
      <b class="v" :class="{ bad: kpi.attention }">{{ kpi.attention }} <span class="of">of {{ kpi.machines }}</span></b>
      <div class="bd"><span v-if="kpi.cd" class="tag warn">{{ kpi.cd }} IN ZONE C/D</span><span v-if="kpi.anomaly" class="tag warn">{{ kpi.anomaly }} ANOMALY</span></div>
      <span class="d">{{ kpi.attention ? 'เครื่องที่อยู่โซน C/D หรือถูกทำเครื่องหมายผิดปกติ' : 'Every machine is inside its ISO zone' }}</span>
    </div>
    <div class="c">
      <span class="t">Reporting</span>
      <b class="v">{{ kpi.reporting }} <span class="of">/ {{ kpi.sensorsTotal }} sensors</span></b>
      <div class="bd"><span v-if="kpi.offline" class="tag">{{ kpi.offline }} OFFLINE</span></div>
      <span class="d">{{ kpi.offline ? 'ไม่ส่งข้อมูลเกิน 3 เท่าของรอบวัด (อย่างน้อย 1 วัน)' : 'Every sensor is being polled' }}</span>
    </div>
    <div class="c">
      <span class="t">Alarms, last 24h</span>
      <b class="v" :class="{ bad: kpi.alarms24 }">{{ kpi.alarms24 }}</b>
      <div class="bd"></div>
      <span class="d" :class="{ up: kpi.above30 }">↗ {{ kpi.above30 }} sensors above their 30-day baseline</span>
    </div>
  </div>
</template>

<script setup>
import ZoneBadge from './ZoneBadge.vue'
defineProps({ kpi: Object })
</script>

<style scoped>
.kp { display: flex; flex-wrap: wrap; gap: 16px; }
.c { flex: 1 1 240px; min-width: 0; box-sizing: border-box; display: flex; flex-direction: column; gap: 10px; padding: 18px 20px; background: var(--card); border: 1px solid var(--ln); border-radius: 10px; }
.t { display: flex; justify-content: space-between; font: 600 13px var(--sans); color: var(--mut); }
.ar { font-style: normal; color: var(--mut); }
.v { font: 700 36px/1.1 var(--num); }
.v.bad { color: var(--warn); }
.of { font: 500 14px var(--sans); color: var(--mut); }
.bd { display: flex; flex-wrap: wrap; gap: 6px; min-height: 22px; }
.tag { padding: 2px 8px; border-radius: 4px; font: 700 11px var(--sans); letter-spacing: .04em; color: var(--mut); background: color-mix(in srgb, var(--mut) 14%, transparent); border: 1px solid color-mix(in srgb, var(--mut) 45%, transparent); }
.tag.warn { color: var(--warn); background: color-mix(in srgb, var(--warn) 12%, transparent); border-color: color-mix(in srgb, var(--warn) 45%, transparent); }
.d { font: 12px var(--sans); color: var(--mut); }
.d.up { color: var(--warn); }
</style>
