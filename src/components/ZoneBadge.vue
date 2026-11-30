<template>
  <span v-if="zone" class="zb" :style="{ '--c': ZONE_COLOR[zone] }">{{ zone }} {{ ZONES[zone].name.toUpperCase() }}</span>
  <span v-else class="zb none" title="ยังไม่รู้โซน — ต้องมี Rated Power + Mounting ใน config และมีค่า velocity">—</span>
</template>

<script setup>
import { ZONES } from '../utils/iso10816'
import { ZONE_COLOR } from '../utils/severity'
defineProps({ zone: String })
</script>

<style scoped>
.zb { display: inline-flex; align-items: center; gap: 6px; padding: 2px 8px; border-radius: 4px; font: 700 11px var(--sans); letter-spacing: .04em; white-space: nowrap;
  color: color-mix(in srgb, var(--c) 62%, var(--fg)); background: color-mix(in srgb, var(--c) 14%, transparent); border: 1px solid color-mix(in srgb, var(--c) 50%, transparent); }
.zb::before { content: ''; width: 6px; height: 6px; border-radius: 50%; background: var(--c); }
.zb.none { border: 0; background: none; color: var(--mut); font-weight: 400; padding: 0; }
.zb.none::before { display: none; }
</style>
