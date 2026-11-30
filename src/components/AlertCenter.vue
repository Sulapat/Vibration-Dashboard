<template>
  <div v-if="session.user" ref="box" class="ac">
    <button ref="bellEl" type="button" class="bell" :class="{ d: counts.D, c: !counts.D && counts.C }" :aria-expanded="al.st.open"
      :title="unacked.length ? `มี ${unacked.length} รายการที่ยังไม่ได้รับทราบ` : 'ไม่มีการแจ้งเตือนใหม่'" @click="toggle">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M6 9a6 6 0 1 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9z" /><path d="M10 20a2 2 0 0 0 4 0" />
      </svg>
      <b v-if="unacked.length" class="n">{{ unacked.length > 99 ? '99+' : unacked.length }}</b>
    </button>

    <div v-if="al.st.open" class="pop" :style="pos" role="dialog" aria-label="การแจ้งเตือน">
      <div class="hd">
        <b>แจ้งเตือน Zone C / D</b>
        <span class="m">{{ alerts.length ? `${alerts.length} เซนเซอร์` : 'ปกติทั้งหมด' }}</span>
        <button v-if="unacked.length" type="button" class="lk" @click="al.ackAll">รับทราบทั้งหมด</button>
      </div>

      <div v-if="!alerts.length" class="empty ok">✓ ไม่มีเซนเซอร์ใดอยู่ใน Zone C หรือ D</div>
      <ul v-else class="ls">
        <li v-for="a in alerts" :key="a.id" :class="{ done: !al.isNew(a) }">
          <i class="dot" :style="{ background: ZONE_COLOR[a.zone] }"></i>
          <a class="it" :href="href.analyze(a.co, a.dv)" @click="al.st.open = false">
            <span class="t"><b :style="{ color: ZONE_COLOR[a.zone] }">Zone {{ a.zone }}</b> · {{ ZONES[a.zone].name }}</span>
            <span class="nm">{{ nameOf(a) || a.dv }}</span>
            <span class="m">
              <template v-if="multi">{{ a.co }} · </template>{{ AXES[a.vel.indexOf(a.v)] }} {{ a.v.toFixed(2) }} mm/s<template v-if="a.cls"> (เกิน {{ a.cls.lim[a.zone === 'D' ? 2 : 1] }})</template>
              · {{ a.last.t.replace('T', ' ').slice(0, 16) }}<template v-if="a.stale"> · ไม่ส่งข้อมูล {{ daysText(a.days) }}</template>
            </span>
          </a>
          <button v-if="al.isNew(a)" type="button" class="ak" @click="al.ack(a)">รับทราบ</button>
          <span v-else class="m ok">รับทราบแล้ว</span>
        </li>
      </ul>

      <div class="ft">
        <label v-if="canDesktop"><input type="checkbox" :checked="al.st.pref.desktop" @change="al.setDesktop($event.target.checked)"> แจ้งเตือนบนเดสก์ท็อป (ขณะเปิดแท็บไว้)</label>
        <label v-else class="m" title="เบราว์เซอร์อนุญาต Notification เฉพาะ https:// หรือ localhost"><input type="checkbox" disabled> แจ้งเตือนบนเดสก์ท็อป (ต้องใช้ https)</label>
        <label><input type="checkbox" :checked="al.st.pref.sound" @change="al.setSound($event.target.checked)"> เสียงเตือนเมื่อเข้า Zone D</label>
      </div>
    </div>

    <Teleport to="body">
      <div class="toasts" aria-live="assertive">
        <div v-for="t in al.st.toasts" :key="t.id" class="ts" :style="{ '--c': ZONE_COLOR[t.zone] }">
          <a :href="t.href" @click="al.dismissToast(t.id)"><b>{{ t.title }}</b><span>{{ t.text }}</span></a>
          <button type="button" aria-label="ปิด" @click="al.dismissToast(t.id)">×</button>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, reactive, nextTick, onMounted, onUnmounted } from 'vue'
import { href } from '../router'
import { ZONES } from '../utils/iso10816'
import { ZONE_COLOR } from '../utils/severity'
import { nameOf, daysText } from '../utils/fleet'
import { useSession } from '../composables/useSession'
import { useAlerts, canDesktop, AXES } from '../composables/useAlerts'
import { computed } from 'vue'

const session = useSession()
const al = useAlerts()
const { alerts, unacked, counts } = al
const multi = computed(() => new Set(alerts.value.map(a => a.co)).size > 1)
const box = ref(null), bellEl = ref(null)
// กล่องแจ้งเตือนใช้ตำแหน่งแบบ fixed คำนวณจากกระดิ่งและขนาดหน้าจอ -> ไม่ล้นขอบจอ ไม่ว่ากระดิ่งอยู่ในแถบแคบหรือจอมือถือ
const pos = reactive({ top: '0px', left: '0px', width: '360px', maxHeight: '70vh' })
function place() {
  const b = bellEl.value; if (!b) return
  const r = b.getBoundingClientRect(), M = 12, W = Math.min(360, window.innerWidth - 2 * M)
  const left = Math.max(M, Math.min(r.right - W, window.innerWidth - W - M))
  const top = r.bottom + 6
  pos.left = left + 'px'; pos.top = top + 'px'; pos.width = W + 'px'; pos.maxHeight = Math.max(200, window.innerHeight - top - M) + 'px'
}
function toggle() { al.st.open = !al.st.open; if (al.st.open) { place(); nextTick(place) } }
const reflow = () => { if (al.st.open) place() }
const away = e => { if (al.st.open && box.value && !e.composedPath().includes(box.value)) al.st.open = false }
const esc = e => { if (e.key === 'Escape') al.st.open = false }
onMounted(() => { document.addEventListener('click', away); document.addEventListener('keydown', esc); window.addEventListener('resize', reflow); window.addEventListener('scroll', reflow, true) })
onUnmounted(() => { document.removeEventListener('click', away); document.removeEventListener('keydown', esc); window.removeEventListener('resize', reflow); window.removeEventListener('scroll', reflow, true) })
</script>

<style scoped>
.ac { position: relative; font: 13px var(--sans); }
.bell { position: relative; width: 40px; height: 40px; display: inline-flex; align-items: center; justify-content: center; border: 1px solid var(--ln); border-radius: 999px; background: var(--card); color: var(--mut); cursor: pointer; }
.bell:hover { border-color: var(--acc); color: var(--fg); }
.bell.c { color: #f97316; border-color: #f97316; }
.bell.d { color: #ef4444; border-color: #ef4444; animation: ring 2.4s ease-in-out infinite; }
.n { position: absolute; top: -5px; right: -5px; min-width: 18px; height: 18px; padding: 0 5px; box-sizing: border-box; border-radius: 9px; background: #f97316; color: #fff; font: 600 11px/18px var(--num); text-align: center; }
.bell.d .n { background: #ef4444; }
@keyframes ring { 0%, 100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, .45) } 50% { box-shadow: 0 0 0 6px rgba(239, 68, 68, 0) } }
@media (prefers-reduced-motion: reduce) { .bell.d { animation: none } }
.pop { position: fixed; z-index: 60; display: flex; flex-direction: column; box-sizing: border-box; overflow: hidden; background: var(--card); border: 1px solid var(--ln); border-radius: 8px; box-shadow: 0 8px 24px rgba(0, 0, 0, .3); }
.hd { display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-bottom: 1px solid var(--ln); }
.hd .m { margin-right: auto; }
.m { color: var(--mut); font-size: 11px; }
.ok { color: var(--ok); }
.lk { border: 0; background: transparent; color: var(--acc); font: 500 12px var(--sans); cursor: pointer; }
.lk:hover { text-decoration: underline; }
.empty { padding: 22px 12px; text-align: center; }
.ls { list-style: none; margin: 0; padding: 4px; flex: 1 1 auto; min-height: 0; overflow-y: auto; }
.hd, .ft, .empty { flex: none; }
.ls li { display: flex; align-items: center; gap: 8px; padding: 8px; border-radius: 6px; }
.ls li:hover { background: var(--sel); }
.ls li.done { opacity: .6; }
.dot { flex: none; width: 9px; height: 9px; border-radius: 50%; }
.it { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; color: var(--fg); text-decoration: none; }
.nm { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ak { flex: none; padding: 4px 10px; border: 1px solid var(--ln); border-radius: 6px; background: transparent; color: var(--fg); font: 500 12px var(--sans); cursor: pointer; }
.ak:hover { border-color: var(--acc); }
.ft { display: flex; flex-direction: column; gap: 4px; padding: 10px 12px; border-top: 1px solid var(--ln); }
.ft label { display: flex; align-items: center; gap: 8px; font-size: 12px; cursor: pointer; }
.toasts { position: fixed; top: calc(12px + env(safe-area-inset-top, 0px)); right: 12px; z-index: 100; display: flex; flex-direction: column; gap: 8px; width: min(360px, calc(100vw - 24px)); }
.ts { display: flex; align-items: flex-start; gap: 6px; padding: 10px 12px; background: var(--card); color: var(--fg); border: 1px solid var(--ln); border-left: 4px solid var(--c); border-radius: 6px; box-shadow: 0 8px 24px rgba(0, 0, 0, .35); font: 13px var(--sans); }
.ts a { flex: 1; display: flex; flex-direction: column; gap: 2px; color: inherit; text-decoration: none; }
.ts a span { color: var(--mut); font-size: 12px; }
.ts button { border: 0; background: transparent; color: var(--mut); font-size: 18px; line-height: 1; cursor: pointer; }
</style>
