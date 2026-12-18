<template>
  <div v-if="session.status === 'loading'" class="empty">กำลังโหลด…</div>
  <div v-else-if="session.status === 'error'" class="empty">
    <p>{{ session.error }}</p><button class="btn-s" @click="loadSession">ลองใหม่</button>
  </div>
  <LoginView v-else-if="!session.user" />
  <AccountView v-else-if="session.mustChange" forced />
  <div v-else-if="redirect" class="empty">กำลังพาไปยังหน้าของคุณ…</div>
  <div v-else-if="!ready" class="empty">กำลังโหลดข้อมูล…</div>
  <div v-else-if="d.fatal && route.name !== 'analyze' && route.name !== 'users' && route.name !== 'account'" class="page">
    <AppHeader />
    <div class="empty">{{ d.fatal }}</div>
  </div>
  <UsersView v-else-if="route.name === 'users'" />
  <AccountView v-else-if="route.name === 'account'" />
  <AdminOverview v-else-if="route.name === 'overview'" />
  <CompanyDashboard v-else-if="route.name === 'company'" :key="route.co" />
  <VibrationAnalyze v-else />
</template>

<script setup>
// เปลือกของแอป: ตรวจเซสชันก่อน (login -> เปลี่ยนรหัสชั่วคราว -> ใช้งาน) แล้วสร้าง state ข้อมูลกลาง (useDashboard) แจกให้ทุกหน้า
//   #/            Admin overview (เฉพาะทีมแอดมิน)       #/users     จัดการบริษัท/ผู้ใช้ (เฉพาะผู้มีสิทธิ์ users.manage)
//   #/company/X   Dashboard รายบริษัท                   #/account   เปลี่ยนรหัสผ่านตัวเอง
//   #/analyze     Vibration Analyze
// route guard ตรงนี้ช่วยเรื่องหน้าตา (ลูกค้าถูกพากลับบริษัทตัวเอง) -- ความปลอดภัยจริงอยู่ที่เซิร์ฟเวอร์ ซึ่งตรวจสิทธิ์ทุกคำขอข้อมูล
import { ref, reactive, provide, computed, watch, onMounted } from 'vue'
import { useDashboard } from './composables/useDashboard'
import { startAlerts } from './composables/useAlerts'
import { useSession, loadSession, can, homeHref } from './composables/useSession'
import { route, href, go } from './router'
import AppHeader from './components/AppHeader.vue'
import LoginView from './views/LoginView.vue'
import AccountView from './views/AccountView.vue'
import UsersView from './views/UsersView.vue'
import AdminOverview from './views/AdminOverview.vue'
import CompanyDashboard from './views/CompanyDashboard.vue'
import VibrationAnalyze from './views/VibrationAnalyze.vue'

const session = useSession()
const d = reactive(useDashboard())   // reactive() แกะ .value ให้ ใช้ใน template ได้ตรงๆ
provide('dash', d)
const ready = ref(false)

// ปลายทางที่ผู้ใช้คนนี้ควรอยู่ แทนหน้าที่ขอมา ('' = อยู่ถูกที่แล้ว)
const redirect = computed(() => {
  const u = session.user
  if (!u || session.mustChange) return ''
  if (route.name === 'users' && !can('users.manage')) return homeHref()
  if (session.platform) return ''
  if (route.name === 'overview') return homeHref()
  if (route.name === 'company' && route.co !== u.company) return homeHref()
  if (route.name === 'analyze' && route.query.co !== u.company) return href.analyze(u.company, route.query.dv)
  return ''
})
watch(redirect, h => { if (h) go(h) }, { immediate: true })

onMounted(loadSession)
watch(() => !!session.user && !session.mustChange, async ok => {
  if (ok && !ready.value) { await d.init(); ready.value = true; startAlerts(d) }   // startAlerts: เฝ้า Zone C/D ของทุกบริษัทที่ผู้ใช้เห็น (กระดิ่งบนหัวทุกหน้า)
}, { immediate: true })
watch(() => [route.name, route.co], () => window.scrollTo({ top: 0 }))
</script>
