// เกณฑ์ (Criteria) แยกต่อบริษัท เก็บที่เซิร์ฟเวอร์ (คนในบริษัทเดียวกันเห็นเกณฑ์เดียวกัน) -- ค่าเริ่มต้นคือ ISO 10816-3
// แก้/เพิ่ม/ลบได้เฉพาะผู้มีสิทธิ criteria.edit; ผู้ชมเลือกเกณฑ์ที่ใช้ดูได้ชั่วคราวในหน้านี้ (ไม่บันทึก)
import { reactive, computed, ref } from 'vue'
import { DEFAULT_CRITERIA } from '../utils/iso10816'
import { newId } from '../utils/criteria'
import { getCriteria, putCriteria } from '../api'
import { can } from './useSession'

const clone = o => JSON.parse(JSON.stringify(o))
const byCo = reactive({})          // บริษัท -> { items, activeId, loaded, loading }
const cur = ref('')                // บริษัทที่หน้าวิเคราะห์กำลังดูอยู่
const saveErr = ref('')

const slot = co => {
  if (!byCo[co]) byCo[co] = { items: [clone(DEFAULT_CRITERIA)], activeId: DEFAULT_CRITERIA.id, loaded: false, loading: false, tried: false }
  return byCo[co]
}
async function ensure(co) {
  if (!co) return
  const s = slot(co)
  if (s.loaded || s.loading) return
  s.loading = true
  try {
    const r = await getCriteria(co)
    if (Array.isArray(r.items) && r.items.length) { s.items = r.items; s.activeId = r.items.some(c => c.id === r.activeId) ? r.activeId : r.items[0].id }
    s.loaded = true
  } catch { /* ใช้ค่าเริ่มต้นต่อไป ลองใหม่ตอนเปิดหน้าครั้งหน้า */ }
  finally { s.loading = false; s.tried = true }
}
const activeOf = s => s.items.find(c => c.id === s.activeId) || s.items[0] || null
const persist = async co => {
  if (!can('criteria.edit')) return
  const s = slot(co)
  try { await putCriteria(co, { items: s.items, activeId: s.activeId }); saveErr.value = ''; s.loaded = true }
  catch (e) { saveErr.value = e.message || 'บันทึกเกณฑ์ไม่สำเร็จ' }
}

export function useCriteria() {
  const s = computed(() => slot(cur.value || '__none'))
  return {
    items: computed(() => s.value.items),
    active: computed(() => activeOf(s.value)),
    canEdit: computed(() => can('criteria.edit')),
    saveErr,
    setCompany(co) { cur.value = co; return ensure(co) },
    ensure,
    ensureAll: names => Promise.all(names.map(ensure)),
    settledFor: co => slot(co).tried,   // โหลดเกณฑ์ของบริษัทนี้เสร็จแล้ว (สำเร็จหรือล้มเหลว)
    activeFor: co => activeOf(slot(co)),   // หน้ารวมทุกบริษัท: เกณฑ์ของแต่ละบริษัท
    add(c) { if (!can('criteria.edit')) return null; const st = s.value, item = { ...clone(c), id: newId() }; st.items.push(item); st.activeId = item.id; persist(cur.value); return item },
    update(id, c) { if (!can('criteria.edit')) return; const st = s.value, i = st.items.findIndex(x => x.id === id); if (i < 0) return; st.items[i] = { ...clone(c), id }; st.activeId = id; persist(cur.value) },
    remove(id) { if (!can('criteria.edit')) return; const st = s.value; st.items = st.items.filter(c => c.id !== id); if (st.activeId === id) st.activeId = st.items[0]?.id || null; persist(cur.value) },
    select(id) { const st = s.value; st.activeId = id; persist(cur.value) },
    reset() { if (!can('criteria.edit')) return; const st = s.value, d = clone(DEFAULT_CRITERIA), i = st.items.findIndex(c => c.id === d.id); if (i >= 0) st.items[i] = d; else st.items.unshift(d); st.activeId = d.id; persist(cur.value) },
  }
}
