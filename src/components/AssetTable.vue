<template>
  <section class="at">
    <div class="top">
      <div class="ttl"><h2>Assets</h2><span class="sub">แสดง {{ shown.length }} / {{ assets.length }} เครื่อง · คลิกลูกศรเพื่อกาง เครื่องจักร → อุปกรณ์ → เซนเซอร์ · คลิกชื่อเซนเซอร์เพื่อเปิดใน Vibration Analyze</span></div>
      <div class="chips" role="group" aria-label="กรอง Assets">
        <button v-for="c in CHIPS" :key="c.id" type="button" class="chip" :class="{ on: flt === c.id }" :style="{ '--c': c.c }" @click="flt = c.id">
          <i class="dot"></i>{{ c.label }} <em>{{ count[c.id] }}</em></button>
      </div>
    </div>

    <div class="sc">
      <div class="tb">
        <div class="agrid hd"><span>Asset</span><span>ISO zone</span><span>Model</span><span>Vel (mm/s)</span><span>Acc (m/s²)</span><span>Temp</span><span>vs 30d</span><span>Last seen</span></div>
        <AssetRow v-for="it in flat" :key="it.row.id" :row="it.row" :level="it.level" :expandable="it.expandable" :open="it.open"
          :href="it.row.kind === 'sensor' ? href.analyze(co, it.row.dv) : ''" @toggle="open[it.row.id] = !it.open" />
        <div v-if="!shown.length" class="empty">{{ assets.length ? 'ไม่มีเครื่องที่ตรงกับตัวกรอง' : 'ยังไม่มีข้อมูลของ ' + co }}</div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { reactive, ref, computed } from 'vue'
import { href } from '../router'
import { flatRows, needsAttention } from '../utils/assets'
import AssetRow from './AssetRow.vue'

const props = defineProps({ assets: Array, co: String })
const open = reactive({})                       // id -> กาง/พับ (ไม่ตั้ง = ใช้ค่าเริ่มต้น: machine พับ, unit กาง)
const isOpen = (id, def) => open[id] ?? def
const flt = ref('all')
const CHIPS = [
  { id: 'all', label: 'All', c: 'var(--acc)' },
  { id: 'attention', label: 'Needs attention', c: 'var(--warn)' },
  { id: 'offline', label: 'Offline', c: 'var(--mut)' },
]
const isAtt = needsAttention
const isOff = a => a.model === 'OFFLINE'
const count = computed(() => ({ all: props.assets.length, attention: props.assets.filter(isAtt).length, offline: props.assets.filter(isOff).length }))
const shown = computed(() => props.assets.filter(a => flt.value === 'all' || (flt.value === 'attention' ? isAtt(a) : isOff(a))))
const flat = computed(() => flatRows(shown.value, isOpen))
</script>

<style scoped>
.at { background: var(--card); border: 1px solid var(--ln); border-radius: 10px; overflow: hidden; }
.top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; padding: 16px 20px; border-bottom: 1px solid var(--ln); }
.ttl { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; }
h2 { margin: 0; font: 600 18px var(--sans); }
.sub { margin: 0; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.sc { max-height: none; overflow-x: auto; }
.tb { min-width: 1220px; }
.hd { padding: 10px 16px 10px 19px; background: var(--side); border-bottom: 1px solid var(--ln); font: 600 11px var(--sans); color: var(--mut); }
.empty { padding: 30px; }
</style>
