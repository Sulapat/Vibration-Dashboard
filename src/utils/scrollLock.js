// ล็อกการเลื่อนของหน้าหลังตอนเปิดหน้าต่างทับ (นับจำนวนหน้าต่างที่เปิด เพื่อไม่ให้ปลดล็อกก่อนเวลาเมื่อสลับหน้าต่างพร้อมกัน)
let n = 0
export function lockScroll(on) {
  n = Math.max(0, n + (on ? 1 : -1))
  document.body.style.overflow = n ? 'hidden' : ''
}
