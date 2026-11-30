<template>
  <section class="cc">
    <div class="hd">
      <a :href="href.company(view.name)" class="ttl">
        <span class="nm">{{ view.name }}</span>
        <span class="sub">{{ view.kpi.machines }} เครื่องจักร · {{ view.kpi.sensorsTotal }} sensors</span>
      </a>
      <select v-model="flt" class="sel" aria-label="Filter">
        <option value="all">Filter: all assets</option>
        <option value="attention">Needs attention</option>
        <option value="offline">Offline</option>
      </select>
    </div>

    <div class="sc">
      <div class="tb">
        <div class="agrid compact th"><span>Assets</span><span>ISO Zone</span><span>Model</span><span>Vel (mm/s)</span><span>Acc (m/s²)</span><span>Temp</span><span>vs 30d</span><span>Last seen</span></div>
        <AssetRow v-for="it in flat" :key="it.row.id" compact :row="it.row" :level="it.level" :expandable="it.expandable" :open="it.open"
          :href="it.row.kind === 'sensor' ? href.analyze(view.name, it.row.dv) : href.company(view.name)" @toggle="open[it.row.id] = !it.open" />
        <div v-if="!view.assets.length" class="empty">ยังไม่มีข้อมูลของ {{ view.name }}</div>
        <div v-else-if="!shown.length" class="empty">ไม่มีเครื่องที่ตรงกับตัวกรอง</div>
      </div>
    </div>
    <a v-if="more > 0" :href="href.company(view.name)" class="more">ดูอีก {{ more }} เครื่อง →</a>

    <div class="ft">
      <div class="st"><span class="lb2">Fleet health</span><b>{{ view.kpi.score ?? '—' }}</b><ZoneBadge v-if="view.kpi.grade" :zone="view.kpi.grade" /></div>
      <div class="st"><span class="lb2">Needs attention</span><b :class="{ bad: view.kpi.attention }">{{ view.kpi.attention }}</b></div>
      <div class="st"><span class="lb2">Reporting</span><b>{{ view.kpi.reporting }}<span class="m of"> / {{ view.kpi.sensorsTotal }}</span></b></div>
    </div>
  </section>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { href } from '../router'
import { flatRows, needsAttention } from '../utils/assets'
import AssetRow from './AssetRow.vue'
import ZoneBadge from './ZoneBadge.vue'

const props = defineProps({ view: Object })
const LIMIT = 5
const flt = ref('all')
const open = reactive({})                       // id -> กาง/พับ (ไม่ตั้ง = ค่าเริ่มต้น: machine พับ, unit กาง)
const isOpen = (id, def) => open[id] ?? def
const match = a => flt.value === 'all' || (flt.value === 'attention' ? needsAttention(a) : a.model === 'OFFLINE')
const matched = computed(() => props.view.assets.filter(match))
const shown = computed(() => matched.value.slice(0, LIMIT))
const more = computed(() => matched.value.length - shown.value.length)
const flat = computed(() => flatRows(shown.value, isOpen))
</script>

<style scoped>
.cc { flex: 1 1 840px; min-width: 0; box-sizing: border-box; display: flex; flex-direction: column; gap: 12px; padding: 18px 20px; background: var(--card); border: 1px solid var(--ln); border-radius: 10px; }
.hd { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.ttl { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.nm { font: 600 20px var(--sans); overflow-wrap: anywhere; }
.sc { overflow-x: auto; max-height: none; }
.tb { min-width: 750px; }
.th { padding: 4px 8px 8px 11px; font: 600 11px var(--sans); color: var(--mut); border-bottom: 1px solid var(--ln); }
.th > span:first-child { padding-left: 34px; }
.more { font: 500 12px var(--sans); color: var(--acc); align-self: flex-start; }
.ft { display: flex; flex-wrap: wrap; gap: 10px 30px; margin-top: auto; padding-top: 14px; border-top: 1px solid var(--ln); }
.st { display: flex; align-items: baseline; gap: 10px; }
.lb2 { font: 12px var(--sans); color: var(--mut); }
.st b { font: 700 20px var(--num); }
.st b.bad { color: var(--warn); }
.of { font-size: 13px; font-weight: 400; }
.empty { padding: 20px; }
</style>
