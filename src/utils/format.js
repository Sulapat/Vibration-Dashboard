export const key = r => `${r.dv}|${r.t}` // ใช้รหัสอุปกรณ์เต็ม (ตัวเลข 4 ตัวท้ายอาจซ้ำข้ามล็อต)
export const f = (v, n = 2) => v.toFixed(n)
export const am = v => (v === 0 ? '0' : Math.abs(v) < 0.001 ? v.toExponential(3) : v.toFixed(4))
