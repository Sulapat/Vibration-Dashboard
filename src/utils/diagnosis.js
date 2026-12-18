// วินิจฉัยความเสียหาย: โครงสร้างข้อมูลผลทำนายของโมเดล + label ของผู้เชี่ยวชาญ (ตรงกับไฟล์ที่ ml/predict.py และ ml/label_api.py สร้าง)
//
//   data/pred/<บริษัท>.json = {
//     generated, pending,                        // pending = จำนวน label ที่ใส่หลังเทรนล่าสุด (ยังไม่ถูกนำไปเทรน)
//     fault:      { id, version, trainedAt, classes[], experimental, nLabels, regression, prevMacroF1, topFeatures[[ชื่อ,ความสำคัญ]..], metrics } | null   // ตัวแยก "ชนิด" ความเสียหาย
//     classifier: { id, version, trainedAt, classes[], experimental, nLabels, regression, prevMacroF1, metrics:{macroF1,accuracy} } | null,
//     anomaly:    { id, version, trainedAt, threshold, nTrain, clusters } | null,
//     captures: { 'dv|เวลา': { label, p, top:[[คลาส,p]..], uncertain,  score, flag, cluster, dev, fault:{label,p,top,uncertain} } }   // ฟิลด์ที่ไม่มี = โมเดลนั้นไม่ได้ทำนาย
//   }
//   label = { id, dv, from, to, cls, evidence:'signal'|'confirmed', note, by, at, saw:{label,p,model}|null }
//           from..to = ช่วงเวลา capture ของเซนเซอร์ dv (capture เดียว from == to)
//
// รูปแบบโมเดลในอนาคต: dashboard ไม่รู้จัก/ไม่สนชนิดไฟล์โมเดล -- อ่านแค่ไฟล์ผลทำนายนี้ ดังนั้นเปลี่ยน/เพิ่มโมเดลที่ฝั่ง ml/ ได้โดยไม่ต้องแก้หน้าเว็บ
export const LABEL_PERM = 'labels.edit'     // สิทธิ์ที่เซิร์ฟเวอร์ต้องกำหนดให้ผู้เชี่ยวชาญ (ทีมแอดมิน platform ใส่ได้เสมอ -- ดู useDiagnosis.canLabel)
export const SEED_CLASSES = ['Normal', 'SATISFACTORY', 'UNSATISFACTORY', 'UNACCEPTABLE', 'Unbalance', 'Misalignment', 'Bearing - Inner race', 'Bearing - Outer race',
  'Bearing - Rolling element', 'Bearing - Cage', 'Looseness', 'Resonance', 'Lubrication', 'Electrical', 'Cavitation']

// ระดับความรุนแรง (ISO 10816 zone) ไม่ใช่ "ชนิด" ความเสียหาย -- ตรงกับ SEVERITY ใน ml/classes.py ; label ประเภทนี้เทรนตัว classifier ส่วนชนิดอื่นเทรนตัว fault
export const SEVERITY_CLASSES = ['SATISFACTORY', 'UNSATISFACTORY', 'UNACCEPTABLE']
const SEV_KEYS = new Set([...SEVERITY_CLASSES, 'zone b', 'zone c', 'zone d', 'โซน b', 'โซน c', 'โซน d'].map(c => c.toLowerCase()))

/** เทียบชื่อคลาสโดยไม่สนตัวพิมพ์/ช่องว่าง/เครื่องหมาย (ตรงกับ classes.norm_key ฝั่ง Python) */
export const normKey = s => String(s ?? '').normalize('NFC').toLowerCase().replace(/[^\p{L}\p{N}\p{M}]+/gu, ' ').trim()

/** 'normal' | 'severity' | 'fault' | '' -- ใช้เลือกว่าตอนบันทึก label จะเทียบกับผลทำนายของโมเดลตัวไหน */
export function kindOf(cls) {
  const k = normKey(cls)
  return !k ? '' : k === 'normal' || k === 'ปกติ' ? 'normal' : SEV_KEYS.has(k) ? 'severity' : 'fault'
}

/** label ที่ครอบ capture (dv, t) -- ถ้าซ้อนกันใช้ตัวที่แก้ล่าสุด ; ไม่มี = null */
export function labelFor(items, dv, t) {
  let best = null
  for (const l of items || []) if (l.dv === dv && l.from <= t && t <= l.to && (!best || l.at > best.at)) best = l
  return best
}

/** ผู้เชี่ยวชาญเทียบกับโมเดล: 'none' (ยังไม่มี label) | 'confirm' (ตรงกับที่โมเดลทาย) | 'correct' (โมเดลทายผิด) | 'new' (โมเดลไม่ได้ทาย) */
export function verdictOf(pred, label) {
  if (!label) return 'none'
  if (!pred?.label) return 'new'
  return normKey(pred.label) === normKey(label.cls) ? 'confirm' : 'correct'
}

export const fmtT = t => String(t || '').replace('T', ' ').slice(0, 16)
export const pct = p => (typeof p === 'number' ? Math.round(p * 100) + '%' : '—')

/** ชื่อคลาสที่แนะนำตอนพิมพ์: จากเซิร์ฟเวอร์ (seed + ที่เคยใช้) + คลาสของโมเดล ไม่ซ้ำ (เทียบด้วย normKey) */
export function suggestClasses(server, modelClasses) {
  const seen = new Set(), out = []
  for (const c of [...(server?.length ? server : SEED_CLASSES), ...(modelClasses || [])]) {
    const k = normKey(c)
    if (k && !seen.has(k)) { seen.add(k); out.push(c) }
  }
  return out
}

/** ข้อความอธิบายสถานะโมเดลสำหรับหัวการ์ด */
export function modelLine(doc) {
  const c = doc?.classifier, a = doc?.anomaly, f = doc?.fault, bits = []
  if (f) bits.push(`ตัวแยกชนิดเสียหาย ${fmtT(f.trainedAt)} · ${f.nLabels} captures${f.metrics?.macroF1 != null ? ' · F1 ' + f.metrics.macroF1.toFixed(2) : ''}`)
  if (c) bits.push(`ตัวแยกชนิด ${fmtT(c.trainedAt)} · ${c.nLabels} captures${c.metrics?.macroF1 != null ? ' · F1 ' + c.metrics.macroF1.toFixed(2) : ''}`)
  if (a) bits.push(`ตรวจความผิดปกติ ${fmtT(a.trainedAt)} · ${a.nTrain} captures`)
  return bits.join(' | ')
}
