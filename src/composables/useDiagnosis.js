// ผลทำนายของโมเดล + label ผู้เชี่ยวชาญ แยกต่อบริษัท (singleton เหมือน useCriteria)
// ไม่มีไฟล์ผลทำนาย / เซิร์ฟเวอร์ยังไม่มี /api/labels = หน้าเว็บทำงานต่อได้ แค่บอกสถานะในการ์ด ไม่พัง
import { reactive, computed, ref } from 'vue'
import { getPred, getLabels, postLabel, deleteLabel } from '../api'
import { useSession, can } from './useSession'
import { LABEL_PERM, labelFor, suggestClasses } from '../utils/diagnosis'

const byCo = reactive({})          // บริษัท -> { pred, items, classes, labelsOk, loaded, loading, err }
const cur = ref('')

// ต้องคืนค่าจาก byCo[co] (reactive proxy) ไม่ใช่ออบเจ็กต์ที่เพิ่งสร้าง -- ไม่งั้นการแก้ค่าแล้วหน้าเว็บไม่อัปเดต
const slot = co => {
  if (!byCo[co]) byCo[co] = { pred: null, items: [], classes: [], labelsOk: true, loaded: false, loading: false, err: '' }
  return byCo[co]
}

async function load(co, force = false) {
  if (!co) return
  const s = slot(co)
  if ((s.loaded && !force) || s.loading) return
  s.loading = true
  const [p, l] = await Promise.allSettled([getPred(co), getLabels(co)])
  s.pred = p.status === 'fulfilled' ? p.value : null
  if (l.status === 'fulfilled') { s.items = l.value.items || []; s.classes = l.value.classes || []; s.labelsOk = true }
  else { s.labelsOk = false; if (l.reason?.status && l.reason.status !== 404) s.err = l.reason.message || '' }
  s.loaded = true; s.loading = false
}

export function useDiagnosis() {
  const session = useSession()
  const s = computed(() => slot(cur.value || '__none'))
  const co = () => cur.value
  return {
    pred: computed(() => s.value.pred),
    items: computed(() => s.value.items),
    labelsOk: computed(() => s.value.labelsOk),
    loading: computed(() => s.value.loading),
    err: computed(() => s.value.err),
    classes: computed(() => suggestClasses(s.value.classes, [...(s.value.pred?.classifier?.classes || []), ...(s.value.pred?.fault?.classes || [])])),
    // ใส่ label ได้: มีสิทธิ์ labels.edit หรือเป็นทีมแอดมิน (เป็นแค่การซ่อนปุ่ม -- เซิร์ฟเวอร์ตรวจสิทธิ์จริงทุกคำขอ)
    canLabel: computed(() => s.value.labelsOk && (can(LABEL_PERM) || !!session.platform)),
    setCompany(c) { cur.value = c; return load(c) },
    reload() { return load(cur.value, true) },
    predOf: rec => (rec && s.value.pred?.captures?.[`${rec.dv}|${rec.t}`]) || null,
    labelAt: rec => (rec ? labelFor(s.value.items, rec.dv, rec.t) : null),
    forSensor: dv => s.value.items.filter(l => l.dv === dv).sort((a, b) => (a.at < b.at ? 1 : -1)),
    async save(payload) {
      const c = co(), r = await postLabel(c, payload), it = r.item, st = slot(c)
      st.items = [...st.items.filter(x => x.id !== it.id), it]
      if (!st.classes.includes(it.cls)) st.classes = [...st.classes, it.cls]
      return it
    },
    async remove(id) {
      const c = co(); await deleteLabel(c, id)
      const st = slot(c); st.items = st.items.filter(x => x.id !== id)
    },
  }
}
