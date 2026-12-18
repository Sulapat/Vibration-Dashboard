// สะพานไป ml/label_api.py (บันทึก/อ่าน/ลบ label ผู้เชี่ยวชาญ) -- เรียก Python ทีละคำขอ (python -m ml.label_cli) ไม่มี dependency เพิ่ม
// เรียงคิวทีละคำขอ + timeout ; ไม่มี Python (python = '') -> enabled=false แล้ว app.mjs ตอบ 404 เหมือนเดิม หน้าเว็บบอกว่ายังไม่รองรับ
import { spawn } from 'node:child_process'

export function createLabels({ python = '', root = process.cwd(), dataDir, timeoutMs = 15_000 } = {}) {
  let chain = Promise.resolve()
  const call = payload => new Promise(resolve => {
    const done = (status, body) => resolve({ status, body })
    let out = '', err = '', settled = false
    const child = spawn(python, ['-m', 'ml.label_cli'], {
      cwd: root, windowsHide: true,
      env: { ...process.env, VG_ROOT: root, VG_DATA: dataDir, PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1' },
    })
    const fin = (status, body) => { if (!settled) { settled = true; clearTimeout(timer); done(status, body) } }
    const timer = setTimeout(() => { child.kill(); fin(503, { error: 'labels_timeout' }) }, timeoutMs)
    child.stdout.setEncoding('utf8'); child.stderr.setEncoding('utf8')
    child.stdout.on('data', d => { out += d })
    child.stderr.on('data', d => { err += d })
    child.on('error', e => { console.warn('[labels] เรียก Python ไม่ได้:', e.message); fin(503, { error: 'labels_unavailable' }) })
    child.on('close', code => {
      try {
        const r = JSON.parse(out)
        if (Number.isInteger(r.status) && r.body && typeof r.body === 'object') return fin(r.status, r.body)
      } catch { /* ตกลงไปด้านล่าง */ }
      console.warn(`[labels] label_cli จบด้วยรหัส ${code}: ${err.trim().slice(0, 300)}`)
      fin(502, { error: 'labels_failed' })
    })
    child.stdin.on('error', () => {})
    child.stdin.end(JSON.stringify(payload))
  })
  return {
    enabled: !!python,
    // คืน { status, body } เสมอ ไม่ throw
    handle(method, parts, body, user) {
      const p = chain.then(() => call({ method, parts, body, user }))
      chain = p.catch(() => {})
      return p
    },
  }
}
