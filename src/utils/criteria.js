// ฟังก์ชันช่วยของหน้าเกณฑ์ (Criteria): สร้างตาราง, ตรวจความถูกต้อง, จัดรูปข้อมูลก่อนบันทึก
export const BOUNDS = ['A|B', 'B|C', 'C|D']
export const LADDER = [0.28, 0.45, 0.71, 1.12, 1.8, 2.8, 4.5, 7.1, 11.2, 18, 28, 45] // ลำดับความเร็วมาตรฐานที่ใช้เป็นแถวของตาราง (mm/s rms)

export const fmt = v => String(+Number(v).toFixed(3))
export const zoneOf = (v, lim) => (v <= lim[0] + 1e-9 ? 'A' : v <= lim[1] + 1e-9 ? 'B' : v <= lim[2] + 1e-9 ? 'C' : 'D')

let _k = 0
export const newKey = () => ++_k
// ใช้ Math.random แทน crypto.randomUUID เพราะเปิดผ่าน http://192.168.x.x (ไม่ใช่ secure context) แล้ว randomUUID จะไม่มีให้ใช้
export const newId = () => 'c-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 7)

/** classes -> [[mm/s, in/s, ['A'|'B'|'C'|'D' ต่อแต่ละ class]]] เรียงจากมากไปน้อย */
export function buildTable(classes) {
  const cls = (classes || []).filter(c => c.lim && c.lim.every(x => Number.isFinite(Number(x))))
  if (!cls.length) return []
  const lims = cls.flatMap(c => c.lim.map(Number))
  const seen = new Map()
  ;[...LADDER, ...lims].forEach(v => seen.set(v.toFixed(3), v))
  const vals = [...seen.values()]
  const maxCD = Math.max(...cls.map(c => Number(c.lim[2]))), minAB = Math.min(...cls.map(c => Number(c.lim[0])))
  if (Math.max(...vals) <= maxCD) vals.push(+(maxCD * 1.5).toPrecision(2))   // ให้มีแถวที่เป็นโซน D เสมอ
  if (Math.min(...vals) >= minAB) vals.push(+(minAB * 0.6).toPrecision(2))   // และแถวที่เป็นโซน A
  return vals.sort((a, b) => b - a).map(v => [v, (v / 25.4).toFixed(3), cls.map(c => zoneOf(v, c.lim.map(Number)))])
}

/** ตรวจฟอร์ม -> รายการข้อความผิดพลาด (ว่าง = ใช้ได้) */
export function validate(f) {
  const errs = []
  if (!String(f.title || '').trim()) errs.push('กรอกชื่อเกณฑ์')
  if (!f.classes?.length) errs.push('ต้องมีอย่างน้อย 1 Class')
  ;(f.classes || []).forEach((c, i) => {
    const nm = String(c.name || '').trim() || `Class ${i + 1}`
    if (!String(c.name || '').trim()) errs.push(`Class ลำดับที่ ${i + 1}: กรอกชื่อ`)
    const L = (c.lim || []).map(x => (String(x).trim() === '' ? NaN : Number(x)))
    if (L.length !== 3 || L.some(x => !Number.isFinite(x) || x <= 0)) errs.push(`${nm}: ค่า A|B, B|C, C|D ต้องเป็นตัวเลขมากกว่า 0`)
    else if (!(L[0] < L[1] && L[1] < L[2])) errs.push(`${nm}: ต้องเรียงค่า A|B < B|C < C|D`)
  })
  return errs
}

/** ฟอร์ม -> ข้อมูลที่เก็บจริง (ตัดช่องว่าง, แปลงเป็นตัวเลข, ตัดคีย์ภายในฟอร์ม) */
export function normalize(f) {
  return {
    title: String(f.title).trim(), code: String(f.code || '').trim(),
    description: String(f.description || '').trim(), note: String(f.note || '').trim(),
    classes: f.classes.map(c => ({ name: String(c.name).trim(), desc: String(c.desc || '').trim(), short: String(c.short || '').trim(), lim: c.lim.map(Number) })),
  }
}
