// บันทึกเหตุการณ์บนไทม์ไลน์ (เช่น "เปลี่ยนตลับลูกปืน", "ซ่อมบำรุง") -- จำต่อเซนเซอร์ในเบราว์เซอร์นี้ (localStorage)
import { reactive, watch } from 'vue'

const LS = 'vg.events.v1'
const load = () => { try { const a = JSON.parse(localStorage.getItem(LS)); return Array.isArray(a) ? a.filter(e => e && e.dv && e.t && e.text) : [] } catch { return [] } }
const state = reactive({ items: load() })
watch(() => state.items, v => { try { localStorage.setItem(LS, JSON.stringify(v)) } catch { /* ไม่เป็นไร */ } }, { deep: true })

const id = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6)

/** t = 'YYYY-MM-DDTHH:MM' (เวลาท้องถิ่น รูปแบบเดียวกับ capture) */
export function useEvents() {
  return {
    of: dv => state.items.filter(e => e.dv === dv).sort((a, b) => (a.t < b.t ? -1 : a.t > b.t ? 1 : 0)),
    add(dv, t, text) {
      text = String(text || '').trim()
      if (!dv || !t || !text) return false
      state.items.push({ id: id(), dv, t, text: text.slice(0, 200) })
      return true
    },
    remove(eid) { const i = state.items.findIndex(e => e.id === eid); if (i >= 0) state.items.splice(i, 1) },
  }
}
