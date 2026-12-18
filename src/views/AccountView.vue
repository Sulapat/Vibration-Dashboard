<template>
  <div :class="forced ? 'forced' : 'page'">
    <template v-if="!forced">
      <a class="back" :href="session.platform ? href.overview() : href.company(session.user.company)">← กลับ</a>
      <AppHeader title="บัญชีของฉัน" :subtitle="session.user.company + ' · ' + session.user.username + ' · ' + (ROLE_LABEL[session.user.role] || '')" />
    </template>
    <form class="box" @submit.prevent="submit" novalidate>
      <div class="brand" :class="{ sm: !forced }">{{ forced ? 'ตั้งรหัสผ่านใหม่' : 'เปลี่ยนรหัสผ่าน' }}</div>
      <p v-if="forced" class="sub" style="margin: 0">บัญชีนี้ใช้รหัสผ่านชั่วคราว กรุณาตั้งรหัสผ่านของคุณเองก่อนเข้าใช้งาน</p>
      <label class="fld">{{ forced ? 'รหัสผ่านชั่วคราวที่ได้รับ' : 'รหัสผ่านปัจจุบัน' }}
        <input v-model="cur" type="password" autocomplete="current-password" />
      </label>
      <label class="fld">รหัสผ่านใหม่ (อย่างน้อย 10 ตัวอักษร)
        <input v-model="next" type="password" autocomplete="new-password" />
      </label>
      <label class="fld">พิมพ์รหัสผ่านใหม่อีกครั้ง
        <input v-model="again" type="password" autocomplete="new-password" />
      </label>
      <p v-if="next && again && next !== again" class="errmsg">รหัสผ่านทั้งสองช่องไม่ตรงกัน</p>
      <p v-if="err" class="errmsg" role="alert">{{ err }}</p>
      <p v-if="done" class="okmsg" role="status">เปลี่ยนรหัสผ่านแล้ว</p>
      <button class="btn-p" :disabled="!ok || busy">{{ busy ? 'กำลังบันทึก…' : forced ? 'บันทึกและเข้าใช้งาน' : 'เปลี่ยนรหัสผ่าน' }}</button>
      <button v-if="forced" type="button" class="btn-s" @click="logout">ออกจากระบบ</button>
    </form>
  </div>
</template>

<script setup>
// ใช้สองแบบ: forced = บัญชีใหม่/ถูกรีเซ็ตรหัส ต้องเปลี่ยนก่อนเข้าระบบ, ปกติ = เปลี่ยนเองจากเมนูผู้ใช้
import { ref, computed } from 'vue'
import { href } from '../router'
import { useSession, changePassword, logout, ROLE_LABEL } from '../composables/useSession'
import AppHeader from '../components/AppHeader.vue'

defineProps({ forced: Boolean })
const session = useSession()
const cur = ref(''), next = ref(''), again = ref(''), busy = ref(false), err = ref(''), done = ref(false)
const ok = computed(() => cur.value && next.value.length >= 10 && next.value === again.value && next.value !== cur.value)
async function submit() {
  if (!ok.value || busy.value) return
  busy.value = true; err.value = ''; done.value = false
  try { await changePassword(cur.value, next.value); cur.value = next.value = again.value = ''; done.value = true }
  catch (e) { err.value = e.message || 'เปลี่ยนรหัสผ่านไม่สำเร็จ' }
  finally { busy.value = false }
}
</script>

<style scoped>
.forced { min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 24px 16px; box-sizing: border-box; }
.box { width: 100%; max-width: 400px; display: flex; flex-direction: column; gap: 14px; padding: 26px 28px; background: var(--card); border: 1px solid var(--ln); border-radius: 12px; box-sizing: border-box; }
.brand { font: 600 22px var(--sans); }
.brand.sm { font-size: 16px; }
.back { font: 500 13px var(--sans); color: var(--mut); align-self: flex-start; margin-bottom: -10px; }
</style>
