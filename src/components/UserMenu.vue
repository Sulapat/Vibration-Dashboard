<template>
  <details v-if="session.user" ref="box" class="um">
    <summary :title="session.user.company + ' · ' + session.user.username">
      <span class="av" aria-hidden="true">{{ session.user.username.slice(0, 1).toUpperCase() }}</span>
      <span class="who"><b>{{ session.user.username }}</b><span class="m">{{ session.user.company }}</span></span>
    </summary>
    <div class="pop" @click="close">
      <div class="role m">{{ ROLE_LABEL[session.user.role] || session.user.role }}</div>
      <a v-if="can('users.manage')" :href="href.users()">จัดการบริษัท / ผู้ใช้</a>
      <a :href="href.account()">เปลี่ยนรหัสผ่าน</a>
      <button type="button" @click="logout">ออกจากระบบ</button>
    </div>
  </details>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { href } from '../router'
import { useSession, can, logout, ROLE_LABEL } from '../composables/useSession'

const session = useSession()
const box = ref(null)
const close = () => { if (box.value) box.value.open = false }
const away = e => { if (box.value?.open && !e.composedPath().includes(box.value)) close() }
onMounted(() => document.addEventListener('click', away))
onUnmounted(() => document.removeEventListener('click', away))
</script>

<style scoped>
.um { position: relative; font: 13px var(--sans); }
summary { list-style: none; display: flex; align-items: center; gap: 10px; cursor: pointer; padding: 3px 12px 3px 4px; height: 40px; box-sizing: border-box; border: 1px solid var(--ln); border-radius: 999px; background: var(--card); }
summary::-webkit-details-marker { display: none; }
summary:hover { border-color: var(--acc); }
.av { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: var(--acc); color: var(--bg); font: 600 13px var(--sans); }
.who { display: flex; flex-direction: column; line-height: 1.2; text-align: left; }
.who b { font-weight: 600; max-width: 140px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.who .m { font-size: 11px; max-width: 140px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pop { position: absolute; right: 0; top: calc(100% + 6px); z-index: 50; min-width: 200px; display: flex; flex-direction: column; padding: 6px; background: var(--card); border: 1px solid var(--ln); border-radius: 8px; box-shadow: 0 8px 24px rgba(0, 0, 0, .25); }
.role { padding: 6px 10px; font-size: 11px; }
.pop a, .pop button { text-align: left; padding: 8px 10px; border: 0; border-radius: 6px; background: transparent; color: var(--fg); font: 13px var(--sans); cursor: pointer; text-decoration: none; }
.pop a:hover, .pop button:hover { background: var(--sel); color: var(--fg); }
</style>
