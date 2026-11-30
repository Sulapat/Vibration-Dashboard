<template>
  <header class="ah">
    <div class="l">
      <h1><a :href="homeHref()">Patineer</a><template v-if="title"> <span class="sl">/</span> {{ title }}</template></h1>
      <div v-if="subtitle" class="sub">{{ subtitle }}</div>
      <nav class="nav" aria-label="หน้า">
        <a :href="homeHref()" :class="{ on: route.name !== 'analyze' }">Dashboard</a>
        <a :href="href.analyze(co)" :class="{ on: route.name === 'analyze' }">Vibration Analyze</a>
      </nav>
    </div>
    <div class="r"><slot /><AlertCenter /><UserMenu /></div>
  </header>
</template>

<script setup>
import { route, href } from '../router'
import { homeHref } from '../composables/useSession'
import UserMenu from './UserMenu.vue'
import AlertCenter from './AlertCenter.vue'
defineProps({ title: String, subtitle: String, co: String })
</script>

<style scoped>
.ah { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; }
h1 { font-weight: 500; font-size: 34px; }
.sl { color: var(--mut); font-weight: 400; }
.nav { display: flex; gap: 6px; margin-top: 12px; }
.nav a { font: 500 13px var(--sans); padding: 5px 12px; border: 1px solid var(--ln); border-radius: 6px; background: var(--card); color: var(--mut); }
.nav a.on { color: var(--bg); background: var(--acc); border-color: var(--acc); }
.nav a:hover:not(.on) { border-color: var(--acc); color: var(--fg); }
.r { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
</style>
