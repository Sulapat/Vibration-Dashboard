<template>
  <div class="page">
    <a v-if="session.platform" class="back" :href="href.overview()">← ทุกบริษัท</a>
    <AppHeader :title="co" :co="co" :subtitle="subtitle">
      <span v-if="cr.active" class="crit m" title="เกณฑ์ที่ใช้คิดโซน (ผู้มีสิทธิ์แก้ได้ในหน้า Vibration Analyze)">เกณฑ์: {{ cr.active.title }}</span>
      <select v-if="session.platform" class="sel big" aria-label="Selector" :value="co" @change="go(href.company($event.target.value))">
        <option v-for="c in d.companies" :key="c.name" :value="c.name">{{ c.name }}</option>
      </select>
      <a class="sel big lnk" :href="href.analyze(co)">Vibration Analyze →</a>
    </AppHeader>

    <div v-if="!company" class="empty">ไม่พบบริษัท “{{ co }}” ในข้อมูล<template v-if="session.platform"> — <a :href="href.overview()">กลับไปหน้ารวม</a></template></div>
    <div v-else-if="!view" class="empty">กำลังโหลดข้อมูล {{ co }}…</div>
    <template v-else>
      <CompanyKpis :kpi="view.kpi" />
      <AssetTable :assets="view.assets" :co="co" />
    </template>
  </div>
</template>

<script setup>
import { reactive, computed, inject, onMounted } from 'vue'
import { route, href, go } from '../router'
import { useCriteria } from '../composables/useCriteria'
import { useSession } from '../composables/useSession'
import { buildCompanyView } from '../utils/assets'
import AppHeader from '../components/AppHeader.vue'
import CompanyKpis from '../components/CompanyKpis.vue'
import AssetTable from '../components/AssetTable.vue'

const d = inject('dash')
const cr = reactive(useCriteria())
const session = useSession()
const co = computed(() => route.co)
const company = computed(() => d.companies.find(c => c.name === co.value) || null)
cr.setCompany(co.value)   // เกณฑ์ของบริษัทนี้ (เก็บบนเซิร์ฟเวอร์)
onMounted(() => { if (company.value) d.selectCompany(co.value) })   // โหลดข้อมูลบริษัทนี้ (และให้ Vibration Analyze เปิดมาที่บริษัทเดียวกัน)
const view = computed(() => buildCompanyView(company.value, d.cache, d.metas, cr.active))
const subtitle = computed(() => view.value ? `${view.value.kpi.machines} เครื่องจักร · ${view.value.kpi.sensorsTotal} sensors` + (d.updated ? ' · อัปเดต ' + d.updated.replace('T', ' ').slice(0, 16) : '') : '')
</script>

<style scoped>
.back { font: 500 13px var(--sans); color: var(--mut); align-self: flex-start; margin-bottom: -10px; }
.crit { font-size: 12px; }
.sel.big { min-width: 0; height: 40px; padding: 0 14px; font-size: 14px; display: inline-flex; align-items: center; }
select.sel.big { min-width: 170px; }
.lnk { text-decoration: none; }
</style>
