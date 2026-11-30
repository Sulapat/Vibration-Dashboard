// เทียบสเปกตรัมปัจจุบันกับ baseline: หายอด (local max) ของปัจจุบันที่สูงกว่า baseline ชัดเจน
// cur/base = แอมพลิจูดต่อ bin (หน่วยเดียวกัน, ยาวเท่ากัน)
export function growthPeaks(cur, base, { ratio = 1.5, minFrac = 0.08, top = 4 } = {}) {
  if (!cur?.length || base?.length !== cur.length) return []
  const mxC = Math.max(...cur), mxB = Math.max(...base), eps = Math.max(mxB * 0.02, 1e-12), out = []
  for (let i = 1; i < cur.length - 1; i++) {
    if (!(cur[i] > cur[i - 1] && cur[i] >= cur[i + 1])) continue
    const b = Math.max(base[i - 1], base[i], base[i + 1])          // เผื่อยอดขยับ ±1 bin
    const r = cur[i] / Math.max(b, eps)
    if (r >= ratio && cur[i] - b >= minFrac * mxC) out.push({ k: i, cur: cur[i], base: b, ratio: r, delta: cur[i] - b })
  }
  return out.sort((a, b) => b.delta - a.delta).slice(0, top)
}

/** เส้นอ้างอิงที่ใกล้ความถี่ hz ที่สุดภายในช่วงที่ยอมรับได้ (รอบจริงเพี้ยนจากป้ายเครื่อง ~1–3%, และอย่างน้อย 1 bin) */
export function matchLine(hz, lines, binW = 0, tol = 0.03) {
  let best = null
  for (const l of lines) {
    const d = Math.abs(hz - l.hz)
    if (d <= Math.max(tol * l.hz, binW) && (!best || d < best.d)) best = { d, l }
  }
  return best ? { label: best.l.label, hz: best.l.hz, off: (hz - best.l.hz) / best.l.hz } : null
}
