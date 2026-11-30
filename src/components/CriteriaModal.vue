<template>
  <Teleport to="body">
    <div v-if="open && c" class="cm-back" @mousedown.self="close">
      <div class="cm" role="dialog" aria-modal="true" :aria-label="c.title">
        <header class="cm-hd">
          <div class="ttl">
            <h2>{{ c.title }}</h2>
            <p>View monitoring standard and threshold configuration</p>
          </div>
          <select v-if="items.length > 1" class="pick" :value="c.id" aria-label="เลือกเกณฑ์" @change="emit('select', $event.target.value)">
            <option v-for="i in items" :key="i.id" :value="i.id">{{ i.title }}</option>
          </select>
          <button ref="closeBtn" class="x" aria-label="ปิด" @click="close">✕</button>
        </header>

        <div class="cm-body">
          <section class="box info">
            <button v-if="canDelete" class="del" type="button" title="ลบเกณฑ์นี้" aria-label="ลบเกณฑ์นี้" @click="askDelete">
              <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M3 6h18" /><path d="M8 6V4h8v2" /><path d="M6 6l1 14h10l1-14" /><path d="M10 11v5M14 11v5" />
              </svg>
            </button>
            <div v-if="c.code">
              <span class="lb">Standard</span>
              <span class="tags"><b class="tag acc">{{ c.code }}</b></span>
            </div>
            <div v-if="c.description" class="desc"><span class="lb">Description</span>{{ c.description }}</div>
          </section>

          <section class="box">
            <div class="sec-hd"><b>Zone limits</b><span>mm/s</span></div>
            <div v-for="(k, ki) in c.classes" :key="ki" class="zl">
              <div class="zl-n"><b>{{ k.name }}</b><span>{{ k.desc }}</span></div>
              <div class="zl-v">
                <div v-for="(v, i) in k.lim" :key="i" :class="'b' + i"><span>{{ BOUNDS[i] }}</span><b>{{ fmt(v) }}</b></div>
              </div>
            </div>
          </section>

          <section class="box">
            <div class="sec-hd col"><b>Full Threshold Table</b><span>Vibration severity zones by velocity and equipment class</span></div>
            <div class="tw">
              <table class="tt">
                <thead>
                  <tr>
                    <th colspan="2" class="ttl">{{ c.code || c.title }} vibration standard</th>
                    <th v-for="(k, ki) in c.classes" :key="ki" class="cls"><b>{{ k.name }}</b><span>{{ k.short || k.desc }}</span></th>
                  </tr>
                  <tr class="sub">
                    <th>mm/s rms</th><th>in/s rms</th>
                    <th v-for="(k, ki) in c.classes" :key="ki">Zone</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in table" :key="r[0]">
                    <td class="mm">{{ fmt(r[0]) }}</td>
                    <td class="in">{{ r[1] }}</td>
                    <td v-for="(z, i) in r[2]" :key="i" :class="'z z' + z" :title="z + ' — ' + ZONES[z].name">{{ z }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <ul class="legend">
              <li v-for="(z, k) in ZONES" :key="k"><b :class="'z z' + k">{{ k }}</b><span>{{ k }} — {{ z.note }}</span></li>
            </ul>
            <p v-if="c.note" class="note">{{ c.note }}</p>
          </section>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch, nextTick, onUnmounted } from 'vue'
import { ZONES } from '../utils/iso10816'
import { BOUNDS, buildTable, fmt } from '../utils/criteria'
import { lockScroll } from '../utils/scrollLock'

const props = defineProps({ open: Boolean, criteria: Object, items: { type: Array, default: () => [] }, canDelete: { type: Boolean, default: true } })
const emit = defineEmits(['update:open', 'select', 'delete'])
const c = computed(() => props.criteria)
const table = computed(() => buildTable(c.value?.classes))
const closeBtn = ref(null)
const close = () => emit('update:open', false)
const onKey = e => { if (e.key === 'Escape') close() }
const askDelete = () => { if (window.confirm(`ลบเกณฑ์ "${c.value.title}" ?\nการลบนี้ย้อนกลับไม่ได้ (กู้คืนเฉพาะ ISO 10816-3 ได้จากปุ่มในแถบซ้าย)`)) emit('delete', c.value.id) }

watch(() => props.open, async on => {
  lockScroll(on)
  if (on) { window.addEventListener('keydown', onKey); await nextTick(); closeBtn.value?.focus() }
  else window.removeEventListener('keydown', onKey)
})
onUnmounted(() => { if (props.open) lockScroll(false); window.removeEventListener('keydown', onKey) })
</script>

<style scoped>
.cm-back { position: fixed; inset: 0; z-index: 100; background: rgba(5, 9, 14, .62); display: flex; align-items: flex-start; justify-content: center; padding: 4vh 12px; overflow-y: auto; }
.cm { width: min(900px, 100%); background: var(--bg); color: var(--fg); border: 1px solid var(--ln); border-radius: 12px; box-shadow: 0 20px 60px rgba(0, 0, 0, .45); overflow: hidden; }
.cm-hd { display: flex; align-items: flex-start; gap: 12px; padding: 16px 20px; background: var(--card); border-bottom: 1px solid var(--ln); }
.ttl { flex: 1; min-width: 0; }
.cm-hd h2 { margin: 0; font: 600 18px var(--sans); overflow-wrap: anywhere; }
.cm-hd p { margin: 3px 0 0; color: var(--mut); font-size: 12px; }
.pick { flex: none; max-width: 220px; font: 500 12px var(--sans); background: var(--bg); color: var(--fg); border: 1px solid var(--ln); border-radius: 6px; padding: 6px 8px; cursor: pointer; }
.x { flex: none; background: transparent; color: var(--mut); border: 0; font-size: 16px; line-height: 1; padding: 6px 8px; border-radius: 6px; cursor: pointer; }
.x:hover { color: var(--fg); background: var(--sel); }
.cm-body { padding: 16px 20px 20px; display: grid; gap: 14px; }
.box { background: var(--card); border: 1px solid var(--ln); border-radius: var(--r); overflow: hidden; }
.info { position: relative; padding: 14px 16px; display: grid; gap: 12px; }
.info:empty { display: none; }
.del { position: absolute; top: 10px; right: 12px; display: grid; place-items: center; width: 34px; height: 34px; background: transparent; color: var(--mut); border: 1px solid transparent; border-radius: 8px; cursor: pointer; }
.del:hover { color: var(--warn); border-color: color-mix(in srgb, var(--warn) 50%, transparent); background: color-mix(in srgb, var(--warn) 10%, transparent); }
.lb { display: block; color: var(--mut); font: 600 11px var(--sans); margin-bottom: 5px; }
.tags { display: flex; gap: 8px; flex-wrap: wrap; }
.tag { font: 600 11px var(--sans); padding: 3px 9px; border-radius: 5px; border: 1px solid var(--ln); background: var(--bg); color: var(--mut); }
.tag.acc { color: var(--acc); border-color: color-mix(in srgb, var(--acc) 45%, transparent); background: var(--sel); }
.desc { font-size: 13px; padding-right: 40px; }

.sec-hd { display: flex; justify-content: space-between; align-items: baseline; padding: 12px 16px; border-bottom: 1px solid var(--ln); }
.sec-hd b { font: 600 14px var(--sans); }
.sec-hd span { color: var(--mut); font: 12px var(--num); }
.sec-hd.col { flex-direction: column; gap: 2px; }
.sec-hd.col span { font-family: var(--sans); }

.zl { display: flex; justify-content: space-between; align-items: center; gap: 14px; padding: 10px 16px; border-top: 1px solid var(--ln); }
.sec-hd + .zl { border-top: 0; }
.zl-n b { display: block; font: 600 13px var(--sans); }
.zl-n span { color: var(--mut); font-size: 11px; }
.zl-v { display: flex; gap: 22px; flex: none; }
.zl-v div { text-align: right; }
.zl-v span { display: block; color: var(--mut); font: 10px var(--sans); }
.zl-v b { font: 700 13px var(--num); }
.b0 b { color: #ca8a04; } .b1 b { color: #ea580c; } .b2 b { color: #dc2626; }

.tw { overflow-x: auto; padding: 12px 12px 4px; max-height: none; }
.tt { min-width: 640px; border: 1px solid var(--ln); font-family: var(--sans); white-space: normal; }
.tt th, .tt td { text-align: center; border: 1px solid var(--ln); padding: 7px 8px; }
.tt thead th { position: static; background: var(--card); color: var(--fg); }
.tt th.ttl { text-align: left; font: 600 12px var(--sans); }
.tt th.cls b { display: block; font: 600 12px var(--sans); }
.tt th.cls span { display: block; color: var(--mut); font: 400 10px var(--sans); }
.tt tr.sub th { color: var(--mut); font: 500 11px var(--sans); }
.tt td.mm { font: 600 13px var(--num); }
.tt td.in { font: 11px var(--num); color: var(--mut); }
.z { font: 700 12px var(--sans); color: #1a1a1a; }
td.z { border-color: rgba(255, 255, 255, .55); }
.zA { background: #22c55e; } .zB { background: #facc15; } .zC { background: #f97316; } .zD { background: #ef4444; color: #fff; }

.legend { list-style: none; margin: 0; padding: 12px 16px 4px; display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 8px 20px; font-size: 12px; }
.legend li { display: flex; align-items: center; gap: 8px; }
.legend b { display: inline-grid; place-items: center; width: 20px; height: 20px; border-radius: 4px; font-size: 11px; }
.note { margin: 0; padding: 8px 16px 14px; color: var(--mut); font-size: 11px; }
.src { justify-self: start; color: var(--acc); font-size: 12px; text-decoration: none; }
.src:hover { text-decoration: underline; }
</style>
