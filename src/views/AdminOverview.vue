<template>
  <div class="page wide">
    <AppHeader :co="d.co" :subtitle="'Admin · ทุกบริษัท' + (d.updated ? ' · ข้อมูลอัปเดตล่าสุด ' + d.updated.replace('T', ' ').slice(0, 16) : '')">
      <label class="selw"><span class="m">Selector</span>
        <select v-model="sel" class="sel big" aria-label="Selector">
          <option value="ALL">All companies ({{ d.companies.length }})</option>
          <option v-for="c in d.companies" :key="c.name" :value="c.name">{{ c.name }}</option>
        </select>
      </label>
      <button class="sel big" :disabled="d.busy" @click="d.refresh">{{ d.busy ? 'กำลังอ่านข้อมูล…' : d.canRescan ? '↻ อัปเดตข้อมูล' : '↻ โหลดใหม่' }}</button>
    </AppHeader>

    <div v-if="d.stale || (d.status && !d.status.ok)" class="alert" style="margin: 0">
      ⚠ ระบบดึงข้อมูลอัตโนมัติมีปัญหา — สำเร็จล่าสุด {{ d.status.lastOk ? d.status.lastOk.replace('T', ' ').slice(0, 16) : 'ไม่เคย' }}
    </div>
    <div v-if="d.warn" class="alert" style="margin: 0">⚠ สั่งสแกนโฟลเดอร์ raw/ ไม่ได้ — รัน <b>npm run ingest</b> แล้วรีเฟรชหน้า</div>

    <div v-if="loading" class="sub" style="margin: 0">กำลังโหลดข้อมูลทุกบริษัท… ({{ loaded }}/{{ d.companies.length }})</div>
    <div class="cards">
      <CompanyCard v-for="v in shown" :key="v.name" :view="v" />
    </div>
    <div v-if="!shown.length && !loading" class="empty">ยังไม่มีข้อมูล</div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, inject, onMounted } from 'vue'
import { useCriteria } from '../composables/useCriteria'
import { buildCompanyView } from '../utils/assets'
import AppHeader from '../components/AppHeader.vue'
import CompanyCard from '../components/CompanyCard.vue'

const d = inject('dash')
const cr = reactive(useCriteria())
const sel = ref('ALL'), loading = ref(false)
onMounted(async () => { loading.value = true; try { await Promise.all([d.loadAll(), cr.ensureAll(d.companies.map(c => c.name))]) } finally { loading.value = false } })   // หน้านี้ต้องใช้ข้อมูลทุกบริษัท

const loaded = computed(() => d.companies.filter(c => d.cache[c.name]).length)
const shown = computed(() => d.companies.filter(c => sel.value === 'ALL' || c.name === sel.value)
  .map(c => buildCompanyView(c, d.cache, d.metas, cr.activeFor(c.name))).filter(Boolean))
</script>

<style scoped>
.page.wide { max-width: 2200px; }   /* จอกว้าง: การ์ดเรียงได้หลายใบ, จอปกติ: การ์ดเต็มความกว้างทีละใบ -- ไม่ให้ตารางล้นการ์ด */
.cards { display: flex; flex-wrap: wrap; gap: 24px; }
.selw { display: flex; align-items: center; gap: 10px; font: 13px var(--sans); }
.sel.big { min-width: 0; padding: 0 14px; height: 40px; font-size: 14px; }
.selw .sel.big { min-width: 200px; }
</style>
