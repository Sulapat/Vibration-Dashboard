<template>
  <span class="mb" :style="{ '--c': COLOR[model] || 'var(--mut)' }" :title="TIP[model]">{{ model }}</span>
</template>

<script setup>
defineProps({ model: String })
const COLOR = { NORMAL: 'var(--ok)', WATCH: '#e0a800', ANOMALY: 'var(--warn)', OFFLINE: 'var(--mut)' }
const TIP = {
  NORMAL: 'ปกติ (ตามสถานะ ML ของ Vib-Guard ถ้ามี)',
  WATCH: 'เฝ้าดู (ถ้าไม่มีค่า ML: แนวโน้มเพิ่มขึ้น ≥15% / kurtosis ≥4 / ส่งข้อมูลช้า)',
  ANOMALY: 'ผิดปกติ (ถ้าไม่มีค่า ML: โซน C/D หรือเพิ่มขึ้น ≥50% หรือ kurtosis ≥5)',
  OFFLINE: 'ไม่ส่งข้อมูลเกินกำหนด',
}
</script>

<style scoped>
.mb { display: inline-flex; align-items: center; gap: 6px; padding: 2px 8px; border-radius: 4px; font: 700 11px var(--sans); letter-spacing: .04em; white-space: nowrap;
  color: color-mix(in srgb, var(--c) 78%, var(--fg)); background: color-mix(in srgb, var(--c) 13%, transparent); border: 1px solid color-mix(in srgb, var(--c) 45%, transparent); }
.mb::before { content: ''; width: 6px; height: 6px; border-radius: 50%; background: var(--c); }
</style>
