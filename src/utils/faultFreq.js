// เส้นอ้างอิงความถี่บนกราฟ FFT: ฮาร์มอนิกความเร็วรอบ (1X, 2X, 3X) + ความถี่เสียหายของตลับลูกปืน (BPFO/BPFI/BSF/FTF)
// อ่านจาก device.specs: runningSpeed (RPM) และ bearingList = [{ name|position, bpfo, bpfi, bsf, ftf }, ...]
// ค่า bpfo/... ใน bearingList อาจเป็น "เท่าของความเร็วรอบ" (order) หรือ Hz -> BEARING_FREQ_UNIT = 'auto' | 'order' | 'hz'
export const BEARING_FREQ_UNIT = 'auto'
export const HARMONICS = [1, 2, 3]
export const FAULTS = [
  ['bpfo', 'BPFO', ''],          // [key, ป้าย, ลายเส้น SVG]
  ['bpfi', 'BPFI', '6 3'],
  ['bsf', 'BSF', '2 3'],
  ['ftf', 'FTF', '8 3 2 3'],
]
export const BEARING_COLORS = ['#a855f7', '#e0a800', '#e11d74', '#0ea5a5']

const num = v => { const x = typeof v === 'string' ? parseFloat(v) : v; return Number.isFinite(x) && x > 0 ? x : null }
const pick = (o, k) => { const h = Object.keys(o).find(x => x.toLowerCase() === k); return h ? o[h] : undefined }

// ความเร็วรอบ (Hz) จาก RPM ; ไม่มี/ไม่ถูกต้อง = null
export const shaftHz = device => { const r = num(device?.specs?.runningSpeed); return r ? r / 60 : null }

// bearingList -> [{ id, name, faults: [{ k, label, dash, hz, order }] }] ; รับได้ทั้ง array หรือ object ที่ key = ชื่อตลับลูกปืน
export function bearingsOf(device) {
  const raw = device?.specs?.bearingList
  const list = Array.isArray(raw) ? raw : raw && typeof raw === 'object' ? Object.entries(raw).map(([name, v]) => ({ name, ...v })) : []
  const f1 = shaftHz(device)
  return list.filter(b => b && typeof b === 'object').map((b, i) => {
    const vals = FAULTS.map(([k]) => num(pick(b, k)))
    const mx = Math.max(0, ...vals.filter(Boolean))
    const asOrder = BEARING_FREQ_UNIT === 'order' || (BEARING_FREQ_UNIT === 'auto' && mx < 30)   // BPFI เป็น Hz ของเครื่อง ~1500 rpm จะ > 30 เสมอ
    const name = String(pick(b, 'name') ?? pick(b, 'position') ?? pick(b, 'label') ?? pick(b, 'bearingname') ?? `Bearing ${i + 1}`)
    return { id: name + '#' + i, name, faults: FAULTS.map(([k, label, dash], j) => {
      const v = vals[j]
      if (!v) return null
      const hz = asOrder ? (f1 ? v * f1 : null) : v
      return hz ? { k, label, dash, hz, order: f1 ? hz / f1 : null } : null
    }).filter(Boolean) }
  }).filter(b => b.faults.length)
}

// เส้นทั้งหมดที่ตรงกับตัวเลือกที่ติ๊ก ; fmax = Nyquist (Hz) -- เส้นเกินย่านถูกตัดออก
export function refLines(device, { harm, bearings }, fmax) {
  const out = [], f1 = shaftHz(device)
  if (harm && f1) HARMONICS.forEach(n => out.push({ id: n + 'X', hz: f1 * n, label: n + 'X', color: 'var(--fg)', dash: '', group: 'h' }))
  bearingsOf(device).forEach((b, bi) => {
    if (!bearings[b.id]) return
    const c = BEARING_COLORS[bi % BEARING_COLORS.length]
    b.faults.forEach(f => out.push({ id: b.id + f.k, hz: f.hz, label: `${b.name} ${f.label}`, color: c, dash: f.dash, group: b.id }))
  })
  return out.filter(l => l.hz <= fmax).sort((a, b) => a.hz - b.hz)
}
