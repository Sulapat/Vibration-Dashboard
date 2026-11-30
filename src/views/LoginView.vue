<template>
  <main class="lg">
    <form class="box" @submit.prevent="submit" novalidate>
      <div class="brand">Patineer</div>
      <p class="sub" style="margin: 0 0 6px">เข้าสู่ระบบเพื่อดูข้อมูลเครื่องจักรของบริษัทคุณ</p>
      <label class="fld">ชื่อบริษัท
        <input v-model="company" name="company" type="text" autocomplete="organization" autocapitalize="off" spellcheck="false" required :autofocus="!company" />
      </label>
      <label class="fld">Username
        <input v-model="username" name="username" type="text" autocomplete="username" autocapitalize="off" spellcheck="false" required :autofocus="!!company" />
      </label>
      <label class="fld">Password
        <input v-model="password" name="password" type="password" autocomplete="current-password" required />
      </label>
      <p v-if="err" class="errmsg" role="alert">{{ err }}</p>
      <button class="btn-p" :disabled="busy || !company.trim() || !username.trim() || !password">{{ busy ? 'กำลังเข้าสู่ระบบ…' : 'เข้าสู่ระบบ' }}</button>
      <p class="hint">ลืมรหัสผ่านหรือยังไม่มีบัญชี ติดต่อทีมแอดมินของ Patineer</p>
    </form>
  </main>
</template>

<script setup>
import { ref } from 'vue'
import { login, lastCompany } from '../composables/useSession'

const company = ref(lastCompany()), username = ref(''), password = ref(''), busy = ref(false), err = ref('')
async function submit() {
  if (busy.value) return
  busy.value = true; err.value = ''
  try { await login(company.value, username.value, password.value) }
  catch (e) { err.value = e.status === 0 ? 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ ลองใหม่อีกครั้ง' : (e.message || 'เข้าสู่ระบบไม่สำเร็จ'); password.value = '' }
  finally { busy.value = false }
}
</script>

<style scoped>
.lg { min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 24px 16px; box-sizing: border-box; }
.box { width: 100%; max-width: 380px; display: flex; flex-direction: column; gap: 14px; padding: 28px 28px 24px; background: var(--card); border: 1px solid var(--ln); border-radius: 12px; box-sizing: border-box; }
.brand { font: 600 28px var(--sans); letter-spacing: -.01em; }
.hint { margin: 2px 0 0; font: 12px var(--sans); color: var(--mut); text-align: center; }
</style>
