<template>
  <div>
  <div class="ctl"><span>sampling rate (Hz)</span><input type="number" min="0" placeholder="ไม่ทราบ" :value="fs" @change="setFs($event.target.value)">
    <span v-if="!fs">ยังไม่ใส่ fs: แกนความถี่แสดงเป็นสัดส่วนของ Nyquist (×Ny)</span><label class="chip" :class="{on:sharedY}" style="--c:var(--acc)" title="ใช้ช่วงแกน Y เดียวกันทั้ง X/Y/Z เพื่อเปรียบเทียบความรุนแรงระหว่างแกนได้โดยตรง">
      <input type="checkbox" v-model="sharedY"><i class="sw"></i>สเกลแกน Y เท่ากัน</label><span class="sv"><button class="sel" title="บันทึกกราฟเป็นรูป PNG" @click="png">⬇ PNG</button></span></div>
  <div v-if="hasRef" class="refbar">
    <span class="rl">เส้นอ้างอิง</span>
    <label v-if="f1" class="chip" :class="{on:showH}" style="--c:var(--acc)">
      <input type="checkbox" v-model="showH"><i class="sw"></i>1X–3X <em>{{f1.toFixed(2)}} Hz</em></label>
    <label v-for="(b,i) in brgs" :key="b.id" class="chip" :class="{on:onB[b.id]}" :style="{'--c':BC[i%BC.length]}"
      :title="b.faults.map(x=>x.label+' '+x.hz.toFixed(2)+' Hz'+(x.order?' ('+x.order.toFixed(2)+'X)':'')).join(' · ')">
      <input type="checkbox" v-model="onB[b.id]"><i class="sw"></i>{{b.name}}
      <em>{{b.faults.map(x=>x.label+' '+x.hz.toFixed(1)).join(' · ')}} Hz</em></label>
  </div>
  <div v-if="hasRef&&!fs" class="note">ใส่ sampling rate เพื่อแสดงเส้นอ้างอิงบนกราฟ</div>
  <div v-else-if="hasRef&&coarse" class="note">1 จุด ≈ {{binW.toFixed(1)}} Hz กว้างกว่าความถี่รอบเครื่อง — เส้นอยู่ตำแหน่งจริง แต่ยอด 1X/2X/3X รวมอยู่ในจุดเดียว แยกไม่ได้</div>
  <div class="refbar">
    <span class="rl">Baseline</span>
    <button class="chip" @click="$emit('set-baseline')" title="ใช้ capture ที่แสดงอยู่เป็นค่าอ้างอิง (เช่นตอนเครื่องปกติ หรือหลังเปลี่ยนตลับลูกปืน)">ตั้ง capture นี้เป็น baseline</button>
    <button class="chip" @click="$emit('first-baseline')" title="capture แรกสุดของเซนเซอร์ตัวนี้">ใช้ capture แรก</button>
    <label v-if="baseline" class="chip" :class="{on:showBase&&!baseWarn}" style="--c:#9aa7b5">
      <input type="checkbox" v-model="showBase"><i class="dot"></i>{{baseline.t.replace('T',' ')}} <em>{{baseAge}}</em></label>
    <button v-if="baseline" class="chip" @click="$emit('clear-baseline')">ล้าง</button>
    <span v-if="!baseline" class="rl">ยังไม่ได้เลือก — เลือก capture ที่ต้องการจากรายการ/กราฟแนวโน้มแล้วกดตั้งเป็น baseline</span>
  </div>
  <div v-if="baseWarn" class="note">{{baseWarn}}</div>
  <div v-else-if="isSelf" class="note">capture ที่แสดงอยู่คือ baseline เอง — เลือก capture อื่นเพื่อเทียบ</div>
  <div v-if="loHint" class="cap">{{loHint}}</div>
  <div class="cap">{{caption}}</div>
  <div ref="wrap" style="position:relative">
    <svg ref="svg" :viewBox="vbox" style="touch-action:none;user-select:none;cursor:crosshair" @pointerdown="down" @pointermove="move" @pointerup="up" @pointerleave="leave" @dblclick="reset">
      <g v-for="P in panels" :key="P.a">
        <clipPath :id="'cp'+P.a"><rect :x="p" :y="P.t0-3" :width="PW" :height="PH+6"/></clipPath>
        <line v-for="t in xticks" :key="'x'+t.l" :x1="t.x" :x2="t.x" :y1="P.t0" :y2="P.b0" stroke="var(--ln)" opacity=".5"/>
        <g v-for="t in P.yt" :key="'y'+t.l"><line :x1="p" :x2="R" :y1="t.y" :y2="t.y" stroke="var(--ln)" opacity=".6"/>
          <text :x="p-5" :y="t.y+3.5" text-anchor="end" font-size="10" fill="var(--mut)">{{t.l}}</text></g>
        <text :transform="'translate(11 '+(P.t0+P.b0)/2+') rotate(-90)'" text-anchor="middle" font-size="10" fill="var(--mut)">{{UNIT}}</text>
        <text :x="p" :y="P.t0-7" font-size="11"><tspan font-weight="600" :fill="CL[P.a]">{{NM[P.a]}}</tspan><tspan fill="var(--mut)"> | {{rec.t.replace('T',' ')}}</tspan></text>
        <text :x="R" :y="P.t0-7" text-anchor="end" font-size="10" fill="var(--mut)">peak {{am(P.d[P.pk])}} {{UNIT}} @ {{fq(fr(P.pk))}}</text>
        <g :clip-path="'url(#cp'+P.a+')'" style="pointer-events:none">
          <line v-for="l in lines" :key="'r'+l.id" :x1="l.x" :x2="l.x" :y1="P.t0" :y2="P.b0" :stroke="l.color" :stroke-dasharray="l.dash" stroke-width="1" opacity=".75"/>
        </g>
        <g v-if="P.a===0" style="pointer-events:none">
          <text v-for="l in lines" :key="'t'+l.id" :x="l.x+2" :y="P.t0+9+l.row*10" font-size="9" :fill="l.color" paint-order="stroke" stroke="var(--bg)" stroke-width="2.5">{{l.label}}</text>
        </g>
        <g v-if="P.bpts" :clip-path="'url(#cp'+P.a+')'" style="pointer-events:none">
          <polygon :points="P.barea" fill="#9aa7b5" opacity=".18"/>
          <polyline :points="P.bpts" fill="none" stroke="#9aa7b5" stroke-width="1.1" opacity=".9"/>
        </g>
        <polyline :clip-path="'url(#cp'+P.a+')'" fill="none" :stroke="CL[P.a]" stroke-width="1.2" stroke-linejoin="round" :points="P.pts"/>
        <g v-for="g in P.gr" :key="'g'+g.k" style="pointer-events:none"><path v-if="g.x>=p&&g.x<=R" :d="'M'+g.x+' '+(g.y-2)+' l-4 -7 h8 z'" fill="#fbbf24" stroke="var(--bg)" stroke-width=".8"/></g>
        <line v-if="fkx!==null" :x1="fkx" :x2="fkx" :y1="P.t0" :y2="P.b0" stroke="currentColor" stroke-dasharray="4 3" opacity=".8"/>
        <circle v-if="fkx!==null" :cx="fkx" :cy="P.Y(P.d[fkb])" r="3.5" :fill="CL[P.a]" stroke="currentColor"/>
      </g>
      <text v-for="t in xticks" :key="'l'+t.l" :x="t.x" :y="xb+14" text-anchor="middle" font-size="10" fill="var(--mut)">{{t.l}}</text>
      <text :x="R" :y="xb+27" text-anchor="end" font-size="10" fill="var(--mut)">{{fs?'Hz':'×Nyquist'}}</text>
      <line v-if="hv&&!rect" :x1="hv.x" :x2="hv.x" :y1="20" :y2="xb" stroke="currentColor" stroke-dasharray="2 3"/>
      <rect v-if="rect" :x="rect.x" :y="rect.y" :width="rect.w" :height="rect.h" fill="rgba(251,191,36,.15)" stroke="rgb(251,191,36)"/>
    </svg>
    <div v-if="tip" class="tt" :style="tip.style"><div>{{tip.f}}</div><div><span :style="{display:'inline-block',width:'14px',height:'2px',background:CL[tip.a],verticalAlign:'middle',marginRight:'5px'}"></span><b>Freq</b>: {{tip.f}}<br><b style="margin-left:19px">Amp</b>: {{tip.v}} {{UNIT}}</div></div>
  </div>
  <div v-if="grow.length" class="gt">
    <div class="rl" style="margin:10px 0 4px">ยอดที่โตขึ้นจาก baseline <span class="m">(▲ บนกราฟ · ≥ ×{{GR}} และสูงกว่าเดิมชัดเจน · คลิกแถวเพื่อเลือกความถี่)</span></div>
    <div class="sc"><table>
      <thead><tr><th class="l">แกน</th><th>ความถี่</th><th>baseline</th><th>ปัจจุบัน</th><th>เพิ่ม</th><th class="l">ตรงกับ</th></tr></thead>
      <tbody><tr v-for="g in grow" :key="g.a+'-'+g.k" class="rw" @click="fk=fr(g.k)">
        <td class="l"><b :style="{color:CL[g.a]}">{{NM[g.a]}}</b></td><td>{{fq(fr(g.k))}}</td><td>{{am(g.base)}}</td><td>{{am(g.cur)}} {{UNIT}}</td>
        <td><b>×{{g.ratio>=10?g.ratio.toFixed(0):g.ratio.toFixed(1)}}</b></td>
        <td class="l">{{g.match?g.match.label+' '+g.match.hz.toFixed(1)+' Hz ('+(g.match.off>0?'+':'')+(g.match.off*100).toFixed(1)+'%)':'—'}}</td></tr></tbody>
    </table></div>
  </div>
  <div v-else-if="activeBase" class="cap">ไม่พบยอดที่โตขึ้นจาก baseline ชัดเจน</div>
  <div class="cap">ลากครอบบนกราฟเพื่อซูม · คลิกเพื่อเลือกความถี่ · ดับเบิลคลิกเพื่อรีเซ็ตซูม</div></div>
</template>

<script>
import { ref, reactive, computed, watch } from 'vue'
import { NB, CL, NM, LO_NB, LO_G } from '../utils/constants'
import { nice, ticks } from '../utils/axis'
import { am } from '../utils/format'
import { acc, UNIT } from '../utils/units'
import { growthPeaks, matchLine } from '../utils/baseline'
import { shaftHz, bearingsOf, refLines, BEARING_COLORS } from '../utils/faultFreq'
import { svgToPng, safeName } from '../utils/exporter'
export default {
  props: { rec: Object, fs: [Number, String], label: { type: String, default: '' }, device: Object, baseline: Object, baseWarn: { type: String, default: '' }, lo: Object, loState: { type: String, default: '' } },
  emits: ['want-lo', 'update:fs', 'set-baseline', 'first-baseline', 'clear-baseline'],
  setup(props, { emit }) {
    const SW = 900, p = 48, PW = SW - 10 - p, PH = 96, ST = 130, T0 = 20, SH = T0 + 2 * ST + PH + 30, xb = T0 + 2 * ST + PH, R = SW - 10;
    const vx = ref(null), vy = ref([null, null, null]), fk = ref(null), hv = ref(null), dr = ref(null), svg = ref(null), wrap = ref(null);
    const F = computed(() => props.fs ? props.fs / 2 : 1);
    const fr = k => (k + .5) / S.value.per, cl = (v, l, h) => Math.min(h, Math.max(l, v));
    const fq = r => props.fs ? (r * F.value).toFixed(2) + ' Hz' : r.toFixed(3) + '×Ny';
    const va = computed(() => vx.value ? vx.value[0] : 0), vb = computed(() => vx.value ? vx.value[1] : 1);
    // แหล่งข้อมูลสเปกตรัม: ปกติ 256 จุดทั้งย่าน (S.per = จุดต่อ Nyquist); ซูมเข้าย่านต่ำที่ข้อมูลละเอียดครอบคลุม -> ใช้สเปกตรัมละเอียด (ช่วงนี้ปิดการซ้อน baseline เพราะ baseline เป็นข้อมูลหยาบ)
    const cov0 = computed(() => props.rec && props.rec.n ? LO_NB * 2 * LO_G / props.rec.n : 0);
    const fine = computed(() => { const l = props.lo, n = props.rec && props.rec.n; if (!l || !n) return null; const per = n / (2 * l.g); return vb.value <= l.nb / per + 1e-9 ? { nb: l.nb, p: l.p, per } : null });
    const S = computed(() => fine.value || { nb: NB, p: props.rec.p, per: NB });
    watch([vb, () => props.rec], () => { if (!props.lo && cov0.value && vb.value <= cov0.value + 1e-9) emit('want-lo') });
    const loHint = computed(() => fine.value ? 'สเปกตรัมละเอียดย่านต่ำ' + (props.fs ? ' (≈ ' + (F.value / fine.value.per).toFixed(2) + ' Hz ต่อจุด · ไม่ซ้อน baseline ในช่วงนี้)' : '')
      : cov0.value && vb.value <= cov0.value + 1e-9 ? 'สเปกตรัมละเอียดย่านต่ำ: ' + (props.loState === 'loading' ? 'กำลังโหลด…' : 'ยังไม่มีข้อมูลของ capture นี้ — รัน python ingest.py --full') : '');
    const X = q => p + (q - va.value) / (vb.value - va.value) * PW;
    const xt = computed(() => ticks(va.value * F.value, vb.value * F.value, 6));
    const xticks = computed(() => xt.value.o.map(u => ({ x: X(u / F.value), l: u.toFixed(xt.value.dec) })));
    const showBase = ref(true), GR = 1.5
    const isSelf = computed(() => !!props.baseline && props.baseline.dv === props.rec.dv && props.baseline.t === props.rec.t)
    const activeBase = computed(() => (props.baseline && showBase.value && !props.baseWarn && !isSelf.value && !fine.value ? props.baseline : null))
    const baseAge = computed(() => { const d = (Date.parse(props.rec.t) - Date.parse(props.baseline.t)) / 864e5; return isNaN(d) ? '' : d >= 0 ? `(เก่ากว่า ${d < 1 ? '< 1' : Math.round(d)} วัน)` : `(ใหม่กว่า ${Math.round(-d)} วัน)` })
    // โหมดสเกลแกน Y เท่ากัน: ทั้ง 3 แกนใช้ช่วง y เดียวกัน (จำค่าไว้ในเบราว์เซอร์)
    const LSY = 'vg.fftSharedY'
    let sy = false; try { sy = localStorage.getItem(LSY) === '1' } catch { /* ใช้ค่าเริ่มต้น */ }
    const sharedY = ref(sy)
    watch(sharedY, v => { vy.value = [null, null, null]; try { localStorage.setItem(LSY, v ? '1' : '0') } catch { /* ไม่เป็นไร */ } })
    const i0 = computed(() => Math.max(0, Math.floor(va.value * S.value.per - 1)))
    const i1 = computed(() => Math.min(S.value.nb - 1, Math.ceil(vb.value * S.value.per)))
    const baseP = a => activeBase.value && activeBase.value.p?.[a] ? activeBase.value.p[a].map(acc) : null
    const maxOf = (d, bd) => Math.max(...d.slice(i0.value, i1.value + 1), ...(bd ? bd.slice(i0.value, i1.value + 1) : []))
    const niceHi = mx => { const s = nice(mx / 3); return Math.ceil(mx / s - 1e-9) * s }
    const sharedHi = computed(() => sharedY.value ? niceHi([0, 1, 2].reduce((m, a) => Math.max(m, maxOf(S.value.p[a].map(acc), baseP(a))), 0) || 1) : 0)
    const panels = computed(() => [0, 1, 2].map(a => {
      const t0 = T0 + a * ST, b0 = t0 + PH, d = S.value.p[a].map(acc), bd = baseP(a);
      const i0v = i0.value, i1v = i1.value;
      let lo = 0, hi; const z = vy.value[a];
      if (z) { lo = z.lo; hi = z.hi } else if (sharedY.value) hi = sharedHi.value; else hi = niceHi(maxOf(d, bd) || 1)
      const Y = u => b0 - (u - lo) / (hi - lo) * PH, yt = ticks(lo, hi, 3);
      let pk = i0v; for (let i = i0v; i <= i1v; i++) if (d[i] > d[pk]) pk = i;
      const gr = bd ? growthPeaks(d, bd, { ratio: GR }).map(g => ({ ...g, x: X(fr(g.k)), y: Math.max(t0 + 10, Y(g.cur)) })) : []
      const bp = bd ? bd.map((u, k) => k < i0v || k > i1v ? '' : X(fr(k)).toFixed(1) + ',' + Y(u).toFixed(1)).filter(Boolean) : []
      const bpts = bp.join(' '), barea = bp.length ? bp.join(' ') + ' ' + bp[bp.length - 1].split(',')[0] + ',' + b0 + ' ' + bp[0].split(',')[0] + ',' + b0 : ''
      return { a, t0, b0, lo, hi, Y, d, pk, gr, bpts, barea, yt: yt.o.map(u => ({ y: Y(u), l: u.toFixed(yt.dec) })),
        pts: d.map((u, k) => k < i0v || k > i1v ? '' : X(fr(k)).toFixed(1) + ',' + Y(u).toFixed(1)).filter(Boolean).join(' ') };
    }));
    // ---- เส้นอ้างอิงความถี่ (1X–3X + ตลับลูกปืน) : ติ๊กเปิด/ปิด จำค่าไว้ในเบราว์เซอร์ ----
    const LS = 'vg.fftRef'
    let saved = {}; try { saved = JSON.parse(localStorage.getItem(LS)) || {} } catch { /* ใช้ค่าเริ่มต้น */ }
    const showH = ref(saved.h !== false), onB = reactive({ ...(saved.b || {}) })
    watch([showH, onB], () => { try { localStorage.setItem(LS, JSON.stringify({ h: showH.value, b: { ...onB } })) } catch { /* ไม่เป็นไร */ } }, { deep: true })
    const f1 = computed(() => shaftHz(props.device)), brgs = computed(() => bearingsOf(props.device))
    const hasRef = computed(() => !!f1.value || brgs.value.length > 0)
    const binW = computed(() => props.fs ? props.fs / 2 / S.value.per : 0)
    const coarse = computed(() => !!props.fs && !!f1.value && binW.value > f1.value / 2)
    const lines = computed(() => {
      if (!props.fs) return []
      const L = refLines(props.device, { harm: showH.value, bearings: onB }, F.value).filter(l => l.hz / F.value >= va.value && l.hz / F.value <= vb.value)
      return L.map((l, i) => ({ ...l, x: X(l.hz / F.value), row: i % 4 }))   // row = สลับบรรทัดป้าย กันทับกัน
    })
    const allLines = computed(() => props.fs ? refLines(props.device, { harm: true, bearings: Object.fromEntries(brgs.value.map(b => [b.id, true])) }, F.value) : [])
    const grow = computed(() => panels.value.flatMap(P => P.gr.map(g => ({ ...g, a: P.a, match: props.fs ? matchLine(fr(g.k) * F.value, allLines.value, binW.value) : null }))).sort((x, y) => y.delta - x.delta))   // ไม่จำกัดจำนวน: ตารางต้องตรงกับ ▲ บนกราฟทุกแกน (ต่อแกนจำกัดที่ growthPeaks top)
    const fkx = computed(() => fk.value !== null && fk.value >= va.value && fk.value <= vb.value ? X(fk.value) : null);
    const fkb = computed(() => fk.value === null ? null : bin(fk.value));   // fk = ความถี่ที่เลือก (สัดส่วนของ Nyquist) -> index ในแหล่งข้อมูลที่ใช้อยู่
    const caption = computed(() => {
      const r = props.rec;
      return r.t.replace('T', ' ') + ' · ' + (props.label || r.dv) + (fk.value !== null ? '  ▸ ความถี่ที่เลือก ' + fq(fk.value) + ' · ' + ['X', 'Y', 'Z'].map((n, a) => n + ' ' + am(acc(S.value.p[a][fkb.value])) + ' ' + UNIT).join(' · ') : '');
    });
    const rect = computed(() => {
      const s = dr.value; if (!s) return null; const B = panels.value[s.i];
      const x0 = cl(Math.min(s.c[0], s.n[0]), p, R), x1 = cl(Math.max(s.c[0], s.n[0]), p, R), y0 = cl(Math.min(s.c[1], s.n[1]), B.t0, B.b0), y1 = cl(Math.max(s.c[1], s.n[1]), B.t0, B.b0);
      return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
    });
    const tip = computed(() => hv.value && ({ k: hv.value.k, a: hv.value.a, f: fq(fr(hv.value.k)), v: am(acc(S.value.p[hv.value.a][hv.value.k])),
      style: { left: hv.value.mx + (hv.value.mx > hv.value.W / 2 ? -14 : 14) + 'px', top: hv.value.my + 14 + 'px', transform: hv.value.mx > hv.value.W / 2 ? 'translateX(-100%)' : '' } }));

    const pt = e => { const q = svg.value.getBoundingClientRect(); return [(e.clientX - q.left) * SW / q.width, (e.clientY - q.top) * SH / q.height] };
    const pan = y => cl(Math.floor((y - T0 + 18) / ST), 0, 2);
    const fx = px => va.value + (cl(px, p, R) - p) / PW * (vb.value - va.value);
    const bin = q => cl(Math.round(q * S.value.per - .5), 0, S.value.nb - 1);
    function down(e) { if (e.button) return; const c = pt(e); if (c[0] < p || c[0] > R) return; svg.value.setPointerCapture(e.pointerId); dr.value = { c, n: c, i: pan(c[1]) }; hv.value = null }
    function move(e) {
      const c = pt(e);
      if (dr.value) { dr.value = { ...dr.value, n: c }; return }
      if (c[0] < p || c[0] > R) { hv.value = null; return }
      const w = wrap.value.getBoundingClientRect(), k = bin(fx(c[0]));
      hv.value = { k, a: pan(c[1]), x: X(fr(k)), mx: e.clientX - w.left, my: e.clientY - w.top, W: w.width };
    }
    function up(e) {
      const s = dr.value; if (!s) return; dr.value = null;
      const c = pt(e), dx = Math.abs(c[0] - s.c[0]), dy = Math.abs(c[1] - s.c[1]), B = panels.value[s.i];
      if (dx < 6 && dy < 6) { fk.value = fr(bin(fx(c[0]))); return }
      if (dx >= 6) {
        let a = Math.min(fx(s.c[0]), fx(c[0])), b = Math.max(fx(s.c[0]), fx(c[0]));
        if (b - a < 3 / S.value.per) { const m = (a + b) / 2; a = m - 1.5 / S.value.per; b = m + 1.5 / S.value.per }
        vx.value = [Math.max(0, a), Math.min(1, b)];
      }
      if (dy >= 6) {
        const yv = py => B.lo + (B.b0 - cl(py, B.t0, B.b0)) / PH * (B.hi - B.lo), h = Math.max(yv(s.c[1]), yv(c[1])), l = Math.max(0, Math.min(yv(s.c[1]), yv(c[1])));
        const z = { lo: l, hi: Math.max(h, l + 1e-9) }, nv = vy.value.slice(); if (sharedY.value) nv.fill(z); else nv[s.i] = z; vy.value = nv;
      }
    }
    const png = () => svg.value && svgToPng(svg.value, `fft_${safeName(props.rec?.dv)}_${(props.rec?.t || '').replace(/[:T]/g, '-')}.png`)
    const reset = () => { vx.value = null; vy.value = [null, null, null] };
    watch(() => props.rec, () => { vy.value = [null, null, null] });
    return { sharedY, png, fkb, loHint, showBase, GR, isSelf, activeBase, baseAge, grow, f1, brgs, hasRef, showH, onB, lines, binW, coarse, BC: BEARING_COLORS, UNIT, svg, wrap, SW, SH, p, PW, PH, R, xb, CL, NM, am, fq, fr, panels, xticks, fkx, fk, caption, rect, tip, hv, down, move, up, reset,
      leave: () => { if (!dr.value) hv.value = null }, setFs: v => emit('update:fs', v === '' ? '' : Math.max(0, +v) || ''), vbox: `0 0 ${SW} ${SH}` };
  }
}
</script>

<style scoped>
.ctl{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:10px;font:12px "IBM Plex Mono",monospace;color:var(--mut)}
.ctl .sv{display:flex;gap:10px;margin-left:auto}
.ctl input{width:90px;font:inherit;padding:5px 8px;background:var(--card);color:var(--fg);border:1px solid var(--ln)}
.refbar{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-bottom:8px}
.rl{font:500 12px var(--sans);color:var(--mut);margin-right:2px}
.m{color:var(--mut);font-weight:400;font-size:11px}
.gt table{width:100%}.gt th.l,.gt td.l{text-align:left}
.gt tr.rw{cursor:pointer}.gt tr.rw:hover td{background:var(--sel)}
.gt .sc{max-height:240px}
button.chip:disabled{opacity:.45;cursor:default}
.note{margin:0 0 8px;padding:6px 10px;border-left:3px solid var(--warn);background:color-mix(in srgb,var(--warn) 9%,transparent);border-radius:0 6px 6px 0;font:12px var(--sans)}
.cap{font:12px "IBM Plex Mono",monospace;color:var(--mut);margin:10px 0 4px}
.tt{position:absolute;pointer-events:none;background:var(--bg);border:1px solid var(--ln);padding:6px 9px;font-size:11px;line-height:1.5;white-space:nowrap;z-index:5}
</style>