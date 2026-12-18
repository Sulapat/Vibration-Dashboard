<template>
  <Teleport to="body">
    <div v-if="open" class="ce-back" @mousedown.self="close">
      <form class="ce" role="dialog" aria-modal="true" :aria-label="isNew ? 'เพิ่มเกณฑ์ใหม่' : 'แก้ไขเกณฑ์'" @submit.prevent="save">
        <header class="ce-hd">
          <h2>{{ isNew ? 'เพิ่มเกณฑ์ใหม่' : 'แก้ไขเกณฑ์' }}</h2>
          <button type="button" class="x" aria-label="ปิด" @click="close">✕</button>
        </header>

        <div class="ce-body">
          <label class="f"><span>ชื่อเกณฑ์ *</span><input ref="titleIn" v-model="form.title" placeholder="เช่น ISO 10816-3 (Standard)" /></label>
          <label class="f"><span>รหัสมาตรฐาน</span><input v-model="form.code" placeholder="เช่น ISO-10816" /></label>
          <label class="f"><span>คำอธิบาย</span><textarea v-model="form.description" rows="2" /></label>

          <div class="cls-hd"><b>Zone limits</b><span>mm/s rms · โซน A | B | C | D</span></div>
          <div v-for="(cl, i) in form.classes" :key="cl._k" class="cl">
            <div class="r1">
              <input v-model="cl.name" class="n" placeholder="Class I" aria-label="ชื่อ Class" />
              <input v-model="cl.desc" class="d" placeholder="คำอธิบาย เช่น Class I: under 15 kW" aria-label="คำอธิบาย Class" />
              <button type="button" class="rm" :disabled="form.classes.length < 2" title="ลบ Class นี้" aria-label="ลบ Class นี้" @click="removeClass(i)">✕</button>
            </div>
            <div class="r2">
              <label v-for="(b, j) in BOUNDS" :key="b" class="lim"><span>{{ b }}</span>
                <input v-model="cl.lim[j]" type="number" step="any" min="0" inputmode="decimal" />
              </label>
              <label class="sh"><span>ชื่อย่อหัวตาราง (ไม่บังคับ)</span><input v-model="cl.short" placeholder="เช่น under 15 kW" /></label>
            </div>
          </div>
          <button type="button" class="btn ghost" @click="addClass">+ เพิ่ม Class</button>

          <label class="f"><span>หมายเหตุท้ายตาราง (ไม่บังคับ)</span><textarea v-model="form.note" rows="2" /></label>
          <p class="hint">ตาราง Full Threshold สร้างอัตโนมัติจากค่า Zone limits (≤ A|B = A, ≤ B|C = B, ≤ C|D = C, เกินนั้น = D)</p>
          <ul v-if="tried && errors.length" class="errs" role="alert"><li v-for="e in errors" :key="e">{{ e }}</li></ul>
        </div>

        <footer class="ce-ft">
          <button type="button" class="btn" @click="close">ยกเลิก</button>
          <button type="submit" class="btn primary">บันทึก</button>
        </footer>
      </form>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, reactive, computed, watch, nextTick, onUnmounted } from 'vue'
import { BOUNDS, validate, normalize, newKey } from '../utils/criteria'
import { lockScroll } from '../utils/scrollLock'

const props = defineProps({ open: Boolean, initial: Object }) // initial = เกณฑ์ที่แก้ไข (ไม่ส่ง = เพิ่มใหม่)
const emit = defineEmits(['update:open', 'save'])
const titleIn = ref(null), tried = ref(false)
const isNew = computed(() => !props.initial)

const toForm = c => ({
  title: c?.title || '', code: c?.code || '', description: c?.description || '', note: c?.note || '',
  classes: (c?.classes?.length ? c.classes : [{ name: 'Class 1' }]).map(k => ({
    _k: newKey(), name: k.name || '', desc: k.desc || '', short: k.short || '', lim: [0, 1, 2].map(i => k.lim?.[i] ?? ''),
  })),
})
const form = reactive(toForm(null))
const errors = computed(() => validate(form))
const addClass = () => form.classes.push({ _k: newKey(), name: `Class ${form.classes.length + 1}`, desc: '', short: '', lim: ['', '', ''] })
const removeClass = i => { if (form.classes.length > 1) form.classes.splice(i, 1) }
const close = () => emit('update:open', false)
const save = () => { tried.value = true; if (!errors.value.length) emit('save', normalize(form)) }
const onKey = e => { if (e.key === 'Escape') close() }

watch(() => props.open, async on => {
  lockScroll(on)
  if (on) {
    Object.assign(form, toForm(props.initial)); tried.value = false
    window.addEventListener('keydown', onKey); await nextTick(); titleIn.value?.focus()
  } else window.removeEventListener('keydown', onKey)
})
onUnmounted(() => { if (props.open) lockScroll(false); window.removeEventListener('keydown', onKey) })
</script>

<style scoped>
.ce-back { position: fixed; inset: 0; z-index: 110; background: rgba(5, 9, 14, .62); display: flex; align-items: flex-start; justify-content: center; padding: 4vh 12px; overflow-y: auto; }
.ce { width: min(720px, 100%); background: var(--bg); color: var(--fg); border: 1px solid var(--ln); border-radius: 12px; box-shadow: 0 20px 60px rgba(0, 0, 0, .45); overflow: hidden; }
.ce-hd { display: flex; justify-content: space-between; align-items: center; padding: 14px 20px; background: var(--card); border-bottom: 1px solid var(--ln); }
.ce-hd h2 { margin: 0; font: 600 17px var(--sans); }
.x { background: transparent; color: var(--mut); border: 0; font-size: 16px; line-height: 1; padding: 6px 8px; border-radius: 6px; cursor: pointer; }
.x:hover { color: var(--fg); background: var(--sel); }
.ce-body { padding: 16px 20px; display: grid; gap: 12px; }
.f { display: grid; gap: 5px; }
.f > span, .lim span, .sh span { color: var(--mut); font: 600 11px var(--sans); }
input, textarea { width: 100%; box-sizing: border-box; background: var(--card); color: var(--fg); border: 1px solid var(--ln); border-radius: 6px; padding: 7px 10px; font: 13px var(--sans); }
textarea { resize: vertical; }
input:focus, textarea:focus { outline: 2px solid var(--acc); outline-offset: 0; }
.cls-hd { display: flex; justify-content: space-between; align-items: baseline; margin-top: 4px; padding-top: 12px; border-top: 1px solid var(--ln); }
.cls-hd b { font: 600 14px var(--sans); }
.cls-hd span { color: var(--mut); font: 11px var(--sans); }
.cl { background: var(--card); border: 1px solid var(--ln); border-radius: var(--r); padding: 10px; display: grid; gap: 8px; }
.r1 { display: flex; gap: 8px; }
.r1 .n { flex: 0 0 120px; font-weight: 600; }
.r1 .d { flex: 1; min-width: 0; }
.rm { flex: none; width: 32px; background: transparent; color: var(--mut); border: 1px solid var(--ln); border-radius: 6px; cursor: pointer; }
.rm:hover:not(:disabled) { color: var(--warn); border-color: var(--warn); }
.rm:disabled { opacity: .35; cursor: default; }
.r2 { display: flex; gap: 8px; flex-wrap: wrap; align-items: flex-end; }
.lim { flex: 0 0 96px; display: grid; gap: 4px; }
.lim input { font-family: var(--num); }
.sh { flex: 1 1 200px; display: grid; gap: 4px; }
.btn { font: 500 12px var(--sans); background: var(--card); color: var(--fg); border: 1px solid var(--ln); border-radius: 6px; padding: 7px 14px; cursor: pointer; }
.btn:hover { border-color: var(--acc); }
.btn.ghost { justify-self: start; }
.btn.primary { background: var(--acc); color: var(--bg); border-color: var(--acc); font-weight: 600; }
.hint { margin: 0; color: var(--mut); font-size: 11px; }
.errs { margin: 0; padding: 8px 12px 8px 28px; border-left: 3px solid var(--warn); background: color-mix(in srgb, var(--warn) 9%, transparent); border-radius: 0 6px 6px 0; font-size: 12px; }
.ce-ft { display: flex; justify-content: flex-end; gap: 8px; padding: 12px 20px; background: var(--card); border-top: 1px solid var(--ln); }
</style>
