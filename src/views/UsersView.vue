<template>
  <div class="page">
    <a class="back" :href="href.overview()">← Dashboard</a>
    <AppHeader title="จัดการบริษัท / ผู้ใช้" subtitle="สร้างบัญชีให้ลูกค้า รีเซ็ตรหัสผ่าน และปิดการใช้งาน" />

    <p v-if="err" class="errmsg" role="alert">{{ err }}</p>

    <div class="cols">
      <!-- บริษัท -->
      <section class="card cos">
        <h2>บริษัท</h2>
        <ul class="cl">
          <li v-for="c in companies" :key="c.name">
            <button type="button" :class="{ on: c.name === sel }" @click="pick(c.name)">
              <span class="cn">{{ c.name }}<em v-if="c.platform"> · ทีมแอดมิน</em></span><span class="m">{{ c.users }}</span>
            </button>
          </li>
        </ul>
        <form class="addco" @submit.prevent="addCompany">
          <label class="fld">เพิ่มบริษัทลูกค้า
            <input v-model="newCo" list="avail" placeholder="ชื่อให้ตรงกับบริษัทในข้อมูล" autocomplete="off" />
            <datalist id="avail"><option v-for="n in available" :key="n" :value="n" /></datalist>
          </label>
          <button class="btn-s" :disabled="!newCo.trim() || busy">+ เพิ่มบริษัท</button>
          <p v-if="coNote" class="hint">{{ coNote }}</p>
        </form>
        <p class="hint">ชื่อบริษัทคือสิ่งที่ลูกค้าพิมพ์ในช่อง “ชื่อบริษัท” ตอนล็อกอิน และต้องตรงกับชื่อบริษัทในข้อมูลที่ดึงมา ไม่งั้นลูกค้าจะเข้าได้แต่ไม่เห็นข้อมูล</p>
      </section>

      <!-- ผู้ใช้ของบริษัทที่เลือก -->
      <section class="card usr">
        <h2>ผู้ใช้ของ {{ sel || '—' }}</h2>

        <div v-if="secret" class="okmsg pw" role="status">
          <div>รหัสผ่านชั่วคราวของ <b>{{ secret.who }}</b> — <b>แสดงครั้งเดียว</b> ส่งให้ผู้ใช้แล้วเขาต้องเปลี่ยนรหัสตอนล็อกอินครั้งแรก</div>
          <code>{{ secret.pw }}</code>
          <button class="btn-s" type="button" @click="copy(secret.pw)">{{ copied ? 'คัดลอกแล้ว' : 'คัดลอก' }}</button>
          <button class="btn-s" type="button" @click="secret = null">ปิด</button>
        </div>

        <form v-if="sel" class="adduser" @submit.prevent="addUser">
          <label class="fld">Username<input v-model="nu.username" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="เช่น somchai" /></label>
          <label class="fld">Role
            <select v-model="nu.role"><option v-for="r in roles" :key="r" :value="r">{{ ROLE_LABEL[r] }}</option></select>
          </label>
          <label class="fld">รหัสผ่านเริ่มต้น (เว้นว่าง = สุ่มให้)<input v-model="nu.password" type="text" autocomplete="off" placeholder="อย่างน้อย 10 ตัว" /></label>
          <button class="btn-p" :disabled="!nu.username.trim() || busy">+ เพิ่มผู้ใช้</button>
        </form>

        <div class="sc">
          <table class="ut">
            <thead><tr><th>Username</th><th>Role</th><th>สถานะ</th><th>เข้าใช้ล่าสุด</th><th></th></tr></thead>
            <tbody>
              <tr v-for="u in users" :key="u.id" :class="{ off: u.disabled }">
                <td class="un">{{ u.username }}<em v-if="u.id === me.id"> (คุณ)</em></td>
                <td>
                  <select v-if="roles.length > 1 && u.id !== me.id" class="sel" :value="u.role" :aria-label="'Role ของ ' + u.username" @change="patch(u, { role: $event.target.value })">
                    <option v-for="r in roles" :key="r" :value="r">{{ ROLE_LABEL[r] }}</option>
                  </select>
                  <span v-else>{{ ROLE_LABEL[u.role] }}</span>
                </td>
                <td>{{ u.disabled ? 'ปิดใช้งาน' : u.mustChange ? 'รอตั้งรหัสผ่าน' : 'ใช้งานอยู่' }}</td>
                <td class="m">{{ u.lastLogin ? when(u.lastLogin) : 'ยังไม่เคย' }}</td>
                <td class="act">
                  <button class="btn-s" @click="reset(u)" :disabled="busy">รีเซ็ตรหัส</button>
                  <button v-if="u.id !== me.id" class="btn-s" @click="patch(u, { disabled: !u.disabled })" :disabled="busy">{{ u.disabled ? 'เปิดใช้งาน' : 'ปิดใช้งาน' }}</button>
                  <button v-if="u.id !== me.id" class="btn-s danger" @click="remove(u)" :disabled="busy">ลบ</button>
                </td>
              </tr>
              <tr v-if="!users.length"><td colspan="5" class="empty">ยังไม่มีผู้ใช้ในบริษัทนี้</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { href } from '../router'
import { api } from '../api'
import { useSession, ROLE_LABEL } from '../composables/useSession'
import AppHeader from '../components/AppHeader.vue'

const me = useSession().user
const companies = ref([]), available = ref([]), users = ref([]), sel = ref('')
const newCo = ref(''), coNote = ref(''), err = ref(''), busy = ref(false), secret = ref(null), copied = ref(false)
const nu = reactive({ username: '', role: 'viewer', password: '' })
const isPlatformCo = computed(() => companies.value.find(c => c.name === sel.value)?.platform)
const roles = computed(() => (isPlatformCo.value ? ['platform_admin'] : ['company_admin', 'viewer']))

const when = t => new Date(t).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'short' })   // เซิร์ฟเวอร์เก็บเวลา UTC แสดงเป็นเวลาเครื่องผู้ใช้
const run = async fn => { busy.value = true; err.value = ''; try { return await fn() } catch (e) { err.value = e.message || 'ทำรายการไม่สำเร็จ'; return null } finally { busy.value = false } }
async function loadCompanies() { const r = await api.get('admin/companies'); companies.value = r.companies; available.value = r.available || [] }
async function loadUsers() { users.value = sel.value ? (await api.get('admin/users?company=' + encodeURIComponent(sel.value))).users : [] }
async function pick(name) { sel.value = name; secret.value = null; nu.role = companies.value.find(c => c.name === name)?.platform ? 'platform_admin' : 'viewer'; await run(loadUsers) }
onMounted(async () => {
  await run(loadCompanies)
  const first = companies.value.find(c => !c.platform) || companies.value[0]
  if (first) await pick(first.name)
})

async function addCompany() {
  const r = await run(() => api.post('admin/companies', { name: newCo.value.trim() }))
  if (!r) return
  coNote.value = r.inManifest ? '' : 'เพิ่มแล้ว แต่ยังไม่พบชื่อนี้ในข้อมูลที่ดึงมา — ตรวจว่าสะกดตรงกับชื่อบริษัทใน manifest'
  newCo.value = ''; await loadCompanies(); await pick(r.company.name)
}
async function addUser() {
  const body = { company: sel.value, username: nu.username.trim(), role: nu.role }
  if (nu.password) body.password = nu.password
  const r = await run(() => api.post('admin/users', body))
  if (!r) return
  secret.value = { who: `${sel.value} / ${r.user.username}`, pw: r.initialPassword || nu.password }
  nu.username = ''; nu.password = ''; copied.value = false
  await loadUsers(); await loadCompanies()
}
async function patch(u, body) { if (await run(() => api.patch('admin/users/' + u.id, body))) await loadUsers(); else await loadUsers() }
async function reset(u) {
  if (!confirm(`รีเซ็ตรหัสผ่านของ ${u.username}? เซสชันเดิมของเขาจะถูกตัดออกทันที`)) return
  const r = await run(() => api.patch('admin/users/' + u.id, { resetPassword: true }))
  if (r) { secret.value = { who: `${sel.value} / ${u.username}`, pw: r.initialPassword }; copied.value = false; await loadUsers() }
}
async function remove(u) {
  if (!confirm(`ลบผู้ใช้ ${u.username} ถาวร? (ถ้าแค่ไม่ให้เข้า ใช้ “ปิดใช้งาน” แทน)`)) return
  if (await run(() => api.del('admin/users/' + u.id))) { await loadUsers(); await loadCompanies() }
}
async function copy(t) { try { await navigator.clipboard.writeText(t); copied.value = true } catch { /* เลือกคัดลอกเองได้ */ } }
</script>

<style scoped>
.back { font: 500 13px var(--sans); color: var(--mut); align-self: flex-start; margin-bottom: -10px; }
.cols { display: grid; grid-template-columns: minmax(240px, 300px) 1fr; gap: 20px; align-items: start; }
@media (max-width: 900px) { .cols { grid-template-columns: 1fr; } }
.card { margin: 0; padding: 18px 20px; }
.card h2 { font: 600 16px var(--sans); margin: 0 0 12px; }
.cl { list-style: none; margin: 0 0 16px; padding: 0; display: flex; flex-direction: column; gap: 4px; }
.cl button { width: 100%; display: flex; justify-content: space-between; gap: 8px; padding: 9px 12px; border: 1px solid transparent; border-radius: 6px; background: transparent; color: var(--fg); font: 500 14px var(--sans); cursor: pointer; text-align: left; }
.cl button:hover { background: var(--sel); }
.cl button.on { background: var(--sel); border-color: var(--acc); }
.cn { overflow-wrap: anywhere; } .cn em { font: 400 11px var(--sans); color: var(--mut); font-style: normal; }
.addco { display: flex; flex-direction: column; gap: 8px; padding-top: 14px; border-top: 1px solid var(--ln); }
.hint { margin: 6px 0 0; font: 12px var(--sans); color: var(--mut); }
.adduser { display: grid; grid-template-columns: 1.2fr 1fr 1.4fr auto; gap: 12px; align-items: end; margin-bottom: 16px; padding-bottom: 16px; border-bottom: 1px solid var(--ln); }
@media (max-width: 900px) { .adduser { grid-template-columns: 1fr 1fr; } }
.pw { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; margin-bottom: 14px; }
.pw code { font: 600 15px var(--num); padding: 4px 10px; background: var(--bg); border: 1px solid var(--ln); border-radius: 6px; user-select: all; }
.sc { max-height: none; }
.ut { font: 13px var(--sans); white-space: normal; }
.ut th, .ut td { text-align: left; padding: 10px 8px; }
.ut tr.off td { opacity: .55; }
.ut .un { font-weight: 600; } .ut .un em { font: 400 11px var(--sans); color: var(--mut); font-style: normal; }
.act { display: flex; flex-wrap: wrap; gap: 6px; justify-content: flex-end; }
.ut .sel { min-width: 0; }
</style>
