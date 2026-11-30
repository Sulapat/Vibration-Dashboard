<template>
  <div class="cal">
    <div class="ch"><button @click="mv(-1)">‹</button><span>{{cm}}</span><button @click="mv(1)">›</button></div>
    <div class="cg">
      <i v-for="w in wd" :key="w">{{w}}</i><span v-for="n in cells.first" :key="'e'+n"></span>
      <button v-for="c in cells.days" :key="c.k" :disabled="!c.n" :class="c.n ? ['has', c.k === sel ? 'sl' : ''] : ''" @click="$emit('pick', c.k)">{{c.d}}<small v-if="c.n">{{c.n}}</small></button>
    </div></div>
</template>

<script>
import { ref, computed } from 'vue'
export default {
  props: { recs: Array, sel: String },
  emits: ['pick'],
  setup(props) {
    const last = props.recs.length ? props.recs[props.recs.length - 1].t.slice(0, 7) : new Date().toISOString().slice(0, 7);
    const cm = ref(props.sel !== 'ALL' ? props.sel.slice(0, 7) : last);
    const cnt = computed(() => { const c = {}; props.recs.forEach(r => { const k = r.t.slice(0, 10); c[k] = (c[k] || 0) + 1 }); return c });
    const cells = computed(() => {
      const [y, m] = cm.value.split('-').map(Number);
      const first = new Date(Date.UTC(y, m - 1, 1)).getUTCDay(), n = new Date(Date.UTC(y, m, 0)).getUTCDate();
      return { first, days: Array.from({ length: n }, (_, i) => { const k = cm.value + '-' + String(i + 1).padStart(2, '0'); return { d: i + 1, k, n: cnt.value[k] || 0 } }) };
    });
    const mv = n => { const [y, m] = cm.value.split('-').map(Number); cm.value = new Date(Date.UTC(y, m - 1 + n, 1)).toISOString().slice(0, 7) };
    return { cm, cells, mv, wd: ['อา', 'จ', 'อ', 'พ', 'พฤ', 'ศ', 'ส'] };
  }
}
</script>

<style scoped>
.cal{position:absolute;top:34px;left:0;z-index:5;width:272px;background:var(--card);border:1px solid var(--fg);padding:10px;box-shadow:0 8px 24px rgba(0,0,0,.18)}
.ch{display:flex;justify-content:space-between;align-items:center;font:600 12px "IBM Plex Mono",monospace;margin-bottom:8px}
.ch button{background:none;border:1px solid var(--ln);color:var(--fg);cursor:pointer;padding:2px 9px;font:inherit}
.cg{display:grid;grid-template-columns:repeat(7,1fr);gap:3px;text-align:center;font:11px "IBM Plex Mono",monospace}
.cg i{font-style:normal;color:var(--mut);padding:2px 0}
.cg button{aspect-ratio:1;border:1px solid transparent;background:none;color:var(--mut);opacity:.35;font:inherit;padding:0}
.cg button.has{opacity:1;color:var(--fg);border-color:var(--ln);cursor:pointer;font-weight:600}
.cg button.has:hover{border-color:var(--fg)}
.cg button.sl{background:var(--fg);color:var(--bg);opacity:1}
.cg small{display:block;font-size:8px;line-height:1;opacity:.7}
</style>
