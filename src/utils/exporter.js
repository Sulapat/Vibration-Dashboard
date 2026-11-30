// ส่งออกข้อมูล: CSV, ภาพ PNG ของกราฟ (SVG), และรายงานสรุปรายเครื่องสำหรับพิมพ์/บันทึก PDF
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))

export function download(name, blob) {
  const a = document.createElement('a'), u = URL.createObjectURL(blob)
  a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(u), 4000)
}
export const safeName = s => String(s || 'export').replace(/[^\w.\-ก-๙]+/g, '_').slice(0, 60)

/** rows = [[...],[...]] -> CSV (UTF-8 มี BOM เพื่อให้ Excel อ่านภาษาไทยได้) */
export function csvText(rows) {
  const cell = v => { if (v === null || v === undefined) return ''; const s = String(v); return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s }
  return '﻿' + rows.map(r => r.map(cell).join(',')).join('\r\n') + '\r\n'
}
export const downloadCsv = (name, rows) => download(name, new Blob([csvText(rows)], { type: 'text/csv;charset=utf-8' }))

const LIGHT = { '--bg': '#ffffff', '--card': '#ffffff', '--ln': '#d3dce6', '--fg': '#16212c', '--mut': '#59697a', '--acc': '#1d76b5', '--warn': '#c8372d' }

/** SVG ในหน้า -> ข้อความ SVG ที่เปิดเดี่ยวๆ ได้ (แทนที่ตัวแปร CSS ด้วยค่าจริง) */
export function svgString(svg, light = false) {
  const vb = svg.viewBox.baseVal, cs = getComputedStyle(svg)
  const val = n => (light && LIGHT[n]) || cs.getPropertyValue(n).trim() || '#888'
  let s = new XMLSerializer().serializeToString(svg)
  s = s.replace(/var\((--[\w-]+)\)/g, (_, n) => val(n)).replace(/currentColor/g, val('--fg'))
  // XMLSerializer ใส่ xmlns ที่ root ให้อยู่แล้ว ถ้าเติมซ้ำจะเป็น XML ไม่ถูกต้อง -> รูปโหลดไม่ขึ้น (PNG ส่งออกไม่ได้)
  s = s.replace(/^<svg\b[^>]*>/, tag => {
    tag = tag.replace(/\s(xmlns|width|height|font-family)="[^"]*"/g, '')
    return tag.replace(/^<svg\b/, `<svg xmlns="http://www.w3.org/2000/svg" font-family="${esc(cs.fontFamily).replace(/&quot;/g, "'")}" width="${vb.width}" height="${vb.height}"`)
  })
  return { s, w: vb.width, h: vb.height, bg: val('--card') }
}

export function svgToPng(svg, name, light = false) {
  const { s, w, h, bg } = svgString(svg, light), k = 2, img = new Image()
  img.onload = () => {
    const c = document.createElement('canvas'); c.width = w * k; c.height = h * k
    const g = c.getContext('2d'); g.fillStyle = bg; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height)
    c.toBlob(b => b && download(name, b), 'image/png')
  }
  img.onerror = () => alert('ส่งออกรูป PNG ไม่สำเร็จ (SVG โหลดเป็นรูปไม่ได้)')
  img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(s)
}

/** สร้าง HTML ของรายงานสรุปรายเครื่อง (เฉพาะเนื้อหา ไม่มี <html>/<script>) -- แสดงในหน้าเดียวกันด้วย ReportOverlay แล้วพิมพ์ด้วย window.print()
 *  ไม่เปิดแท็บ/หน้าต่างใหม่ จึงไม่ติด CSP / sandbox / popup blocker / ปัญหาข้ามหน้าต่าง */
export function buildReport({ title, crumb, specs, severityText, kpis, events, criteria, svgs, now = new Date() }) {
  const rows = (o) => o.filter(([, v]) => v !== undefined && v !== null && v !== '' && v !== false)
    .map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join('')
  const html = `<div class="m">${esc(crumb || '')}</div><h1>${esc(title)}</h1>
  <div class="m">สร้างรายงานเมื่อ ${esc(now.toLocaleString('th-TH'))}${criteria ? ' · เกณฑ์: ' + esc(criteria) : ''}</div>
  <h2>ข้อมูลเครื่อง</h2><table>${rows(specs)}</table>
  <h2>ผลการวัดล่าสุด (capture ที่เลือก)</h2>${severityText ? `<p><b>${esc(severityText)}</b></p>` : ''}<table>${rows(kpis)}</table>
  ${svgs.map(x => `<h2>${esc(x.title)}</h2>${x.s}`).join('')}
  <h2>บันทึกเหตุการณ์</h2>${events.length ? `<table>${events.map(e => `<tr><th>${esc(e.t.replace('T', ' '))}</th><td>${esc(e.text)}</td></tr>`).join('')}</table>` : '<p class="m">ไม่มีบันทึก</p>'}`
  return { title, html }
}
