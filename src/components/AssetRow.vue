<template>
  <div class="agrid ar" :class="[row.status, 'k-' + row.kind, { compact, child: level > 0 }]">
    <div class="nm" :style="{ paddingLeft: level * 26 + 'px' }">
      <button v-if="expandable" type="button" class="chev" :class="{ open }" :aria-label="open ? 'ซ่อน' : 'กาง'" :aria-expanded="open" @click="$emit('toggle')">▸</button>
      <span v-else class="chev ph"></span>
      <div v-if="!compact" class="th" :class="row.kind" aria-hidden="true">
        <svg v-if="row.kind === 'machine'" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="12" cy="12" r="3.5" /><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" /></svg>
        <svg v-else-if="row.kind === 'unit'" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="8" /><circle cx="12" cy="12" r="3" /></svg>
        <svg v-else width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="8" y="3" width="8" height="18" rx="2" /><circle cx="12" cy="15" r="1.2" /></svg>
      </div>
      <div class="tx">
        <a v-if="href" :href="href" class="n" title="เปิดใน Vibration Analyze">{{ row.name }}</a>
        <span v-else class="n">{{ row.name }}</span>
        <span class="s m">{{ row.sub }}</span>
      </div>
    </div>

    <!-- ระดับอุปกรณ์/มอเตอร์ (unit) เป็นแค่หัวกลุ่ม: ไม่แสดงสถานะซ้ำกับเซนเซอร์ที่อยู่ข้างใต้ -->
    <div><ZoneBadge v-if="row.kind !== 'unit'" :zone="row.zone" /></div>
    <div><ModelBadge v-if="row.kind !== 'unit'" :model="row.model" /></div>

    <template v-if="row.kind === 'unit'">
      <span></span><span></span><span></span><span></span><span></span>
    </template>
    <template v-else>
      <b v-if="compact" class="cv">{{ num(mv) }}</b>
      <div v-else-if="row.vel" class="ax"><div v-for="(v, i) in row.vel" :key="i"><span class="m">{{ NM[i] ?? 'ch ' + (i + 1) }}</span><b :class="{ lo: v !== mv }">{{ num(v) }}</b></div></div>
      <span v-else class="m">—</span>
      <span v-if="compact" class="cv">{{ num(ma) }}</span>
      <div v-else-if="row.acc" class="ax"><div v-for="(v, i) in row.acc" :key="i"><span class="m">{{ NM[i] ?? 'ch ' + (i + 1) }}</span><b :class="{ lo: v !== ma }">{{ num(v) }}</b></div></div>
      <span v-else class="m">—</span>

      <span class="t">{{ row.temp !== null ? row.temp.toFixed(1) + '°C' : '—' }}</span>
      <span class="pct" :class="pctClass(row.pct)">{{ pctText(row.pct) }}</span>
      <span class="ls m"><i class="dot" :class="{ off: row.model === 'OFFLINE' }"></i>{{ daysText(row.days) }}</span>
    </template>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { NM } from '../utils/constants'
import { daysText } from '../utils/fleet'
import { peak, num, pctText, pctClass } from '../utils/assets'
import ZoneBadge from './ZoneBadge.vue'
import ModelBadge from './ModelBadge.vue'

const props = defineProps({ row: Object, level: { type: Number, default: 0 }, open: Boolean, expandable: Boolean, compact: Boolean, href: String })
defineEmits(['toggle'])
const mv = computed(() => peak(props.row.vel))
const ma = computed(() => peak(props.row.acc))
</script>

<style scoped>
.ar { padding: 14px 16px; border-left: 3px solid var(--ac, transparent); border-bottom: 1px solid var(--ln); background: var(--card); }
.ar.ok { --ac: var(--ok); } .ar.watch { --ac: #e0a800; } .ar.bad { --ac: var(--warn); } .ar.off { --ac: var(--mut); }
.ar.child { padding-top: 10px; padding-bottom: 10px; background: var(--side); border-left-color: transparent; }
.ar.k-unit { background: color-mix(in srgb, var(--side) 70%, var(--card)); }
.ar.compact { padding: 9px 8px; }
.ar.compact.child { padding: 7px 8px; }
.nm { display: flex; align-items: center; gap: 10px; min-width: 0; }
.chev { flex: none; width: 24px; height: 24px; border: 0; border-radius: 4px; background: transparent; color: var(--mut); cursor: pointer; font-size: 13px; transition: transform .15s; padding: 0; }
.chev.ph { cursor: default; }
.chev.open { transform: rotate(90deg); }
.chev:not(.ph):hover { background: var(--sel); }
.th { flex: none; border-radius: 6px; display: flex; align-items: center; justify-content: center; background: var(--bg); border: 1px solid var(--ln); color: var(--mut); }
.th.machine { width: 44px; height: 44px; }
.th.unit { width: 38px; height: 38px; }
.th.sensor { width: 32px; height: 32px; }
.tx { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.n { font: 600 14px var(--sans); overflow-wrap: anywhere; }
.child .n { font-size: 13px; }
.k-sensor .n { font-weight: 500; }
.compact .n { font-size: 13px; }
.s { font-size: 11px; font-family: var(--num); }
.ax { display: flex; flex-direction: column; gap: 2px; font: 12px var(--num); }
.ax > div { display: flex; align-items: baseline; gap: 10px; }
.ax .m { flex: none; min-width: 98px; }   /* ป้ายแกนกว้างเท่ากัน ตัวเลขอยู่ชิดป้าย ตรงใต้หัวคอลัมน์ */
.ax b { font-weight: 700; }
.ax b.lo { font-weight: 400; color: var(--mut); }
.cv { font: 13px var(--num); }
b.cv { font-weight: 700; }
.t { font: 13px var(--num); }
.ls { display: flex; align-items: center; gap: 6px; font: 12px var(--num); }
.dot { width: 6px; height: 6px; border-radius: 50%; background: var(--ok); }
.dot.off { background: var(--mut); }
</style>
