<template>
  <Teleport to="body">
    <div v-if="report" class="rpt-ov" role="dialog" aria-modal="true" @click.self="$emit('close')">
      <div class="rpt-bar">
        <button type="button" class="sel btn" @click="doPrint">🖨 พิมพ์ / บันทึกเป็น PDF</button>
        <button type="button" class="sel btn" @click="$emit('close')">✕ ปิด</button>
        <button v-if="blocked" type="button" class="sel btn" @click="saveHtml">⬇ ดาวน์โหลดเป็นไฟล์ .html</button>
        <span class="rpt-hint">{{ msg || 'ในหน้าต่างพิมพ์ เลือก “บันทึกเป็น PDF” ได้' }}</span>
      </div>
      <!-- เนื้อหาสร้างจาก buildReport ซึ่ง escape ข้อความทุกช่องแล้ว (SVG มาจากกราฟในหน้าเอง) -->
      <div class="rpt-page" v-html="report.html"></div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, watch, onUnmounted } from 'vue'
import { download, safeName } from '../utils/exporter'
const props = defineProps({ report: Object })
const emit = defineEmits(['close'])
const blocked = ref(false), msg = ref('')
// เรียก window.print() แล้วดูว่าเบราว์เซอร์เปิดหน้าต่างพิมพ์จริงไหม (beforeprint) -- ถ้าไม่ แปลว่าถูกบล็อก (เช่น CSP sandbox) ให้บอกและมีทางสำรอง
const doPrint = () => {
  let fired = false
  const on = () => { fired = true }
  window.addEventListener('beforeprint', on, { once: true })
  try { window.print() } catch (e) { console.error('[report] print() error:', e); fired = false }
  setTimeout(() => {
    window.removeEventListener('beforeprint', on)
    if (!fired) { blocked.value = true; msg.value = 'พิมพ์ไม่ได้ (เบราว์เซอร์/เซิร์ฟเวอร์บล็อก) — ลองกด Ctrl+P หรือดาวน์โหลดเป็นไฟล์แทน'; console.warn('[report] window.print() did not trigger beforeprint; CSP sandbox? CSP:', document.querySelector('meta[http-equiv="Content-Security-Policy"]')?.content) }
  }, 600)
}
const saveHtml = () => {
  const css = [...document.styleSheets].flatMap(s => { try { return [...s.cssRules].filter(r => r.cssText.includes('.rpt-')).map(r => r.cssText) } catch { return [] } }).join('\n')
  const doc = `<!doctype html><html lang="th"><head><meta charset="utf-8"><title>${props.report.title.replace(/</g, '&lt;')}</title><style>body{margin:16px}${css}</style></head><body><div class="rpt-page" style="margin:0 auto">${props.report.html}</div></body></html>`
  download(safeName(props.report.title) + '.html', new Blob([doc], { type: 'text/html;charset=utf-8' }))
}
const onKey = e => { if (e.key === 'Escape') emit('close') }
// body.rpt-open ใช้ซ่อนส่วนอื่นของแอปตอนพิมพ์ (ดู dash.css) + ใส่ชื่อรายงานเป็นชื่อไฟล์ PDF ตอนบันทึก
let oldTitle = ''
watch(() => props.report, (r) => {
  if (r) { blocked.value = false; msg.value = ''; oldTitle = document.title; document.title = r.title; document.body.classList.add('rpt-open'); document.addEventListener('keydown', onKey) }
  else { document.body.classList.remove('rpt-open'); if (oldTitle) document.title = oldTitle; document.removeEventListener('keydown', onKey) }
}, { immediate: true })
onUnmounted(() => { document.body.classList.remove('rpt-open'); document.removeEventListener('keydown', onKey); if (oldTitle) document.title = oldTitle })
</script>
