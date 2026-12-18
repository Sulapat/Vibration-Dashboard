// หน่วยความเร่ง: RAW_UNIT = หน่วยของตัวเลขใน data/*.json (ที่ ingest.py คำนวณจากไฟล์ raw), SHOW_UNIT = หน่วยที่แสดงบนหน้าเว็บ
// ตั้งค่าได้ที่นี่ที่เดียว (ตรวจหน่วย raw ด้วย check_units.py ก่อน)
export const G = 9.80665
export const RAW_UNIT = 'm/s²'        // 'g' | 'm/s²'
export const SHOW_UNIT = 'm/s²'    // 'g' | 'm/s²'
export const UNIT = SHOW_UNIT
const toMs2 = RAW_UNIT === 'g' ? G : 1
const factor = SHOW_UNIT === 'm/s²' ? toMs2 : toMs2 / G
export const acc = v => v * factor  // ค่าจาก raw -> หน่วยที่แสดง
