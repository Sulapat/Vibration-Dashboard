// เกณฑ์ตั้งต้น ISO 10816-3 (ตรงกับหน้า Criterias ของ Vib-Guard) -- ใช้เป็นค่าเริ่มต้น และปุ่ม "กู้คืน" จะกลับมาใช้ค่านี้
// lim = ขอบเขตโซน [A|B, B|C, C|D] หน่วย mm/s rms (ตาราง Full Threshold ถูกคำนวณจากค่าเหล่านี้อัตโนมัติ)
export const DEFAULT_CRITERIA = {
  id: 'iso-10816-3',
  title: 'ISO 10816-3 (Standard)',
  code: 'ISO-10816',
  description: 'Standard vibration severity criteria based on ISO 10816-3 for industrial machines.',
  note: 'The published chart prints eight columns (four machine groups × rigid/flexible). Four are stored here, because Group 2 flexible and Group 1 rigid share identical boundaries in the standard; pump groups 3 and 4 are not modelled.',
  classes: [
    { name: 'Class I',   desc: 'Class I: under 15 kW',                                short: 'under 15 kW',                              lim: [0.71, 1.8, 4.5] },
    { name: 'Class II',  desc: 'Class II: 15–300 kW, rigid mounting',                 short: '15–300 kW · rigid',                        lim: [1.12, 2.8, 7.1] },
    { name: 'Class III', desc: 'Class III: 15–300 kW flexible, or over 300 kW rigid', short: '15–300 kW flexible · over 300 kW rigid', lim: [1.8, 4.5, 11.2] },
    { name: 'Class IV',  desc: 'Class IV: over 300 kW, flexible mounting',            short: 'over 300 kW · flexible',                   lim: [2.8, 7.1, 18] },
  ],
}

export const ZONES = {
  A: { name: 'Good',           note: 'New machine condition' },
  B: { name: 'Satisfactory',   note: 'Unlimited long-term operation allowable' },
  C: { name: 'Unsatisfactory', note: 'Short-term operation allowable' },
  D: { name: 'Unacceptable',   note: 'Vibration causes damage' },
}
