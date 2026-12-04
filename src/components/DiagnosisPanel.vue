<template>
  <div class="card dg">
    <h2>วินิจฉัยความเสียหาย
      <span v-if="cl?.experimental" class="tag exp" title="label ยังน้อยหรือความแม่นยำ (CV) ยังไม่ถึงเกณฑ์ ใช้เป็นข้อมูลประกอบ อย่าใช้ตัดสินแทนผู้เชี่ยวชาญ">ทดลอง</span>
      <span class="sub-h">{{ modelLine(doc) }}</span>
    </h2>
    <p v-if="doc?.faultPending" class="note">มี label ชนิดความเสียหายใหม่ {{ doc.faultPending }} รายการที่ยังไม่ถูกนำไปเทรน — จะรวมในรอบเทรนใหม่ครั้งถัดไป</p>
    <p v-if="fl?.regression" class="note warn">⚠ ตัวแยกชนิดความเสียหายรอบล่าสุด (CV F1 {{ fl.metrics?.macroF1?.toFixed(2) }}) ต่ำกว่ารอบก่อน ({{ fl.prevMacroF1?.toFixed(2) }}) — ตรวจว่า label ชนิดที่เพิ่งเพิ่มขัดแย้งกับของเดิมหรือไม่</p>
    <p v-if="doc?.pending" class="note">มี label ใหม่ {{ doc.pending }} รายการที่ยังไม่ถูกนำไปเทรน — จะรวมในรอบเทรนใหม่ครั้งถัดไป</p>
    <p v-if="cl?.regression" class="note warn">⚠ รอบเทรนล่าสุดความแม่นยำ (CV F1 {{ cl.metrics?.macroF1?.toFixed(2) }}) ต่ำกว่ารอบก่อน ({{ cl.prevMacroF1?.toFixed(2) }}) — ตรวจว่า label ที่เพิ่งเพิ่มขัดแย้งกับ label เดิมหรือไม่</p>

    <div class="grid">
      <!-- 0) ชนิดความเสียหาย (role 'fault') -->
      <section v-if="fl || fpred">
        <h3>ชนิดความเสียหาย <small>(Fault type)</small>
          <span v-if="fl?.experimental" class="tag exp" title="label ยังน้อยหรือความแม่นยำ (CV) ยังไม่ถึงเกณฑ์ ใช้เป็นข้อมูลประกอบ">ทดลอง</span></h3>
        <template v-if="fpred?.label">
          <div class="big" :class="{ unc: fpred.uncertain }">{{ fpred.uncertain ? 'ไม่แน่ใจ' : fpred.label }}<small> {{ pct(fpred.p) }}</small></div>
          <div v-if="fpred.uncertain" class="mut">ใกล้เคียงที่สุด: {{ fpred.label }}</div>
          <ul class="top">
            <li v-for="[c, p] in fpred.top" :key="c"><span>{{ c }}</span><i><b :style="{ width: p * 100 + '%' }"></b></i><em>{{ pct(p) }}</em></li>
          </ul>
          <details v-if="fl?.topFeatures?.length" class="hist"><summary>ฟีเจอร์ที่โมเดลใช้ตัดสินมากที่สุด</summary>
            <ul><li v-for="[n, v] in fl.topFeatures.slice(0, 5)" :key="n"><span class="mut sm">{{ n }}</span> <em>{{ v.toFixed(3) }}</em></li></ul></details>
        </template>
        <p v-else-if="fl" class="mut">capture นี้ยังไม่ถูกทำนาย (รอรอบเทรน/ทำนายถัดไป)</p>
        <p v-else-if="!doc" class="mut">{{ noPredText }}</p>
        <p v-else class="mut">ยังไม่มีโมเดลแยกชนิดความเสียหาย — จะเทรนอัตโนมัติเมื่อผู้เชี่ยวชาญ label ชนิดความเสียหาย (เช่น Unbalance, Bearing - Outer race) ได้อย่างน้อย 2 คลาสรวม Normal</p>
      </section>

      <!-- 1) โมเดลระดับความรุนแรง/ตัวแยกเดิม -->
      <section>
        <h3>{{ fl ? 'ระดับความรุนแรง' : 'โมเดลทำนาย' }}</h3>
        <template v-if="pred?.label">
          <div class="big" :class="{ unc: pred.uncertain }">{{ pred.uncertain ? 'ไม่แน่ใจ' : pred.label }}<small> {{ pct(pred.p) }}</small></div>
          <div v-if="pred.uncertain" class="mut">ใกล้เคียงที่สุด: {{ pred.label }}</div>
          <ul class="top">
            <li v-for="[c, p] in pred.top" :key="c"><span>{{ c }}</span><i><b :style="{ width: p * 100 + '%' }"></b></i><em>{{ pct(p) }}</em></li>
          </ul>
        </template>
        <p v-else-if="!doc" class="mut">{{ noPredText }}</p>
        <p v-else-if="!cl" class="mut">ยังไม่มีโมเดล — จะเทรนอัตโนมัติเมื่อผู้เชี่ยวชาญ label ได้จำนวนพอ (อย่างน้อย 2 ชนิด)</p>
        <p v-else class="mut">capture นี้ยังไม่ถูกทำนาย (รอรอบเทรน/ทำนายถัดไป)</p>
      </section>

      <!-- 2) Unsupervised -->
      <section>
        <h3>ความผิดปกติ <small>(Unsupervised)</small></h3>
        <template v-if="pred && pred.score !== undefined">
          <div class="big" :class="{ bad: pred.flag }">{{ Math.round(pred.score * 100) }}<small> / 100 {{ pred.flag ? '· ผิดปกติ' : '· ปกติ' }}</small></div>
          <div class="meter" :title="`เส้นเตือนที่ ${Math.round((an?.threshold ?? .99) * 100)}`"><b :class="{ bad: pred.flag }" :style="{ width: pred.score * 100 + '%' }"></b><i :style="{ left: (an?.threshold ?? .99) * 100 + '%' }"></i></div>
          <dl>
            <dt>กลุ่มรูปแบบสัญญาณ</dt><dd>{{ pred.cluster != null ? '#' + pred.cluster : '—' }}</dd>
            <dt>เทียบ baseline ของเซนเซอร์นี้</dt><dd>{{ pred.dev != null ? '×' + pred.dev.toFixed(1) : '—' }}</dd>
          </dl>
        </template>
        <p v-else class="mut">{{ an ? 'capture นี้ยังไม่ถูกประเมิน' : !doc ? noPredText : 'ยังไม่มีโมเดลตรวจความผิดปกติ (ต้องมีข้อมูลสะสมพอ)' }}</p>
      </section>

      <!-- 3) ผู้เชี่ยวชาญ -->
      <section class="lab">
        <h3>ผู้เชี่ยวชาญระบุความเสียหาย</h3>
        <p v-if="!dg.labelsOk" class="mut">เซิร์ฟเวอร์ยังไม่รองรับ /api/labels — ดู ml/README.md หัวข้อ “ต่อ API label”</p>
        <template v-else>
          <div v-if="current" class="cur">
            <div><b>{{ current.cls }}</b> <span class="tag" :class="current.evidence">{{ current.evidence === 'confirmed' ? 'ยืนยันแล้ว' : 'ประเมินจากสัญญาณ' }}</span></div>
            <div class="mut">{{ verdictText }}</div>
            <div v-if="current.note" class="nt">{{ current.note }}</div>
            <div class="mut sm">{{ current.by }} · {{ current.at.slice(0, 16).replace('T', ' ') }} UTC · {{ current.from === current.to ? fmtT(current.from) : fmtT(current.from) + ' → ' + fmtT(current.to) }}</div>
          </div>
          <p v-else class="mut">capture นี้ยังไม่มี label</p>

          <form v-if="dg.canLabel && rec" class="frm" @submit.prevent="save">
            <label class="f"><span>ชนิดความเสียหาย (พิมพ์ชนิดใหม่ได้)</span>
              <input v-model="form.cls" list="dg-classes" placeholder="เช่น Unbalance, หลวม, Bearing - Outer race" maxlength="60" /></label>
            <datalist id="dg-classes"><option v-for="c in dg.classes" :key="c" :value="c" /></datalist>
            <div class="radio">
              <label><input v-model="form.evidence" type="radio" value="signal" /> ประเมินจากสัญญาณ</label>
              <label title="ถอดตรวจ/ซ่อมแล้วพบความเสียหายจริง -- ให้น้ำหนักตอนเทรนมากกว่า"><input v-model="form.evidence" type="radio" value="confirmed" /> ยืนยันความเสียหายจริงแล้ว</label>
            </div>
            <label class="chk"><input v-model="form.range" type="checkbox" /> ใช้กับหลาย capture ของเซนเซอร์นี้ (ช่วงเวลา)</label>
            <div v-if="form.range" class="rng">
              <select v-model="form.from"><option v-for="t in timeOpts" :key="t" :value="t">{{ fmtT(t) }}</option></select>
              <span>→</span>
              <select v-model="form.to"><option v-for="t in timeOpts" :key="t" :value="t">{{ fmtT(t) }}</option></select>
              <div class="quick"><button type="button" @click="toLatest">ถึงล่าสุด</button><button type="button" @click="wholeDay">ทั้งวันนี้</button></div>
              <div class="mut sm">{{ inRange }} captures ที่ตรงตัวกรอง<template v-if="!form.id && runs.length > 1"> · จะบันทึกเป็น {{ runs.length }} label (แยกตามช่วงที่ต่อเนื่อง) ไม่ครอบ capture ที่ถูกกรองออก</template><template v-else-if="coverAll !== inRange"> · label นี้ครอบคลุมทั้งหมด {{ coverAll }} captures (รวมที่ถูกกรองออก)</template></div>
            </div>
            <label class="f"><span>บันทึกเพิ่มเติม (ไม่บังคับ)</span><textarea v-model="form.note" rows="2" maxlength="500" placeholder="เช่น พบสนิมที่วงนอกตอนถอดตรวจ 12/11"></textarea></label>
            <p v-if="err" class="errmsg" role="alert">{{ err }}</p>
            <div class="btns">
              <button type="submit" class="btn-p" :disabled="busy">{{ form.id ? 'บันทึกการแก้ไข' : 'บันทึก label' }}</button>
              <button v-if="fpred?.label && !fpred.uncertain && !form.id" type="button" class="btn-s" :disabled="busy" title="โมเดลทายถูก: บันทึกเป็น label ชนิดความเสียหายให้เลย" @click="confirmFault">✓ ชนิดถูกต้อง ({{ fpred.label }})</button>
              <button v-if="pred?.label && !pred.uncertain && !form.id" type="button" class="btn-s" :disabled="busy" title="โมเดลทายถูก: บันทึกเป็น label ให้เลย" @click="confirmModel">✓ โมเดลถูกต้อง ({{ pred.label }})</button>
              <button v-if="form.id" type="button" class="btn-s" @click="reset">ยกเลิกแก้ไข</button>
            </div>
            <p class="hint">label จะถูกเก็บถาวร และนำไปเทรนโมเดลใหม่อัตโนมัติในรอบถัดไป</p>
          </form>
        </template>
      </section>
    </div>

    <details v-if="hist.length" class="hist">
      <summary>ประวัติ label ของเซนเซอร์นี้ ({{ hist.length }})</summary>
      <ul>
        <li v-for="l in hist" :key="l.id">
          <a href="#" @click.prevent="emit('goto', `${l.dv}|${l.from}`)"><b>{{ l.cls }}</b> · {{ l.from === l.to ? fmtT(l.from) : fmtT(l.from) + ' → ' + fmtT(l.to) }}</a>
          <span class="tag" :class="l.evidence">{{ l.evidence === 'confirmed' ? 'ยืนยัน' : 'สัญญาณ' }}</span>
          <span v-if="l.saw && l.saw.label !== l.cls" class="mut sm">โมเดลทาย {{ l.saw.label }}</span>
          <span class="mut sm">{{ l.by }}</span>
          <template v-if="dg.canLabel"><button type="button" class="lnk" @click="edit(l)">แก้ไข</button><button type="button" class="lnk del" @click="del(l)">ลบ</button></template>
        </li>
      </ul>
    </details>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { fmtT, pct, verdictOf, modelLine, kindOf } from '../utils/diagnosis'

// times = เวลาที่ผ่านตัวกรองรายการ Captures (ใช้เป็นตัวเลือก) ; allTimes = ทุก capture ของเซนเซอร์ (ใช้นับจำนวนที่ label ครอบจริง)
const props = defineProps({ rec: Object, dg: { type: Object, required: true }, times: { type: Array, default: () => [] }, allTimes: { type: Array, default: null } })
const emit = defineEmits(['goto'])

const pred = computed(() => props.dg.predOf(props.rec))
const doc = computed(() => props.dg.pred)
const cl = computed(() => doc.value?.classifier || null)
const fl = computed(() => doc.value?.fault || null)
// ไม่มีไฟล์ผลทำนายเลย (data/pred/<บริษัท>.json) ≠ ไม่มีโมเดล: โมเดลใน models/ อาจมีอยู่แล้วแต่ยังไม่ได้รันทำนาย
const noPredText = 'ยังไม่มีไฟล์ผลทำนายของบริษัทนี้ (data/pred/<บริษัท>.json) — ยังไม่ได้รันทำนาย ไม่ได้แปลว่าไม่มีโมเดล · รัน npm run serve (ทำนายอัตโนมัติทุก 5 นาที) หรือ npm run serve -- --predict-once'
const fpred = computed(() => pred.value?.fault || null)
// label ชนิดความเสียหายเทียบกับผลของตัว fault ; ระดับความรุนแรง/Normal เทียบกับตัว classifier (ตรงกับที่ฝั่ง Python เทรนแยกกัน)
const predFor = cls => (kindOf(cls) === 'fault' && fl.value ? fpred.value : pred.value)
const modelFor = cls => (kindOf(cls) === 'fault' && fl.value ? fl.value : cl.value)
const an = computed(() => doc.value?.anomaly || null)
const current = computed(() => props.dg.labelAt(props.rec))
const hist = computed(() => (props.rec ? props.dg.forSensor(props.rec.dv) : []))
const verdictText = computed(() => {
  const p = predFor(current.value?.cls)
  return ({
    confirm: '✓ ตรงกับที่โมเดลทาย',
    correct: `โมเดลทาย “${p?.label}” — ผู้เชี่ยวชาญแก้ (ใช้เป็นตัวอย่างแก้ไขตอนเทรนครั้งถัดไป)`,
    new: 'โมเดลยังไม่ได้ทำนาย capture นี้',
  }[verdictOf(p, current.value)] || '')
})

const sortedTimes = computed(() => [...new Set(props.times)].sort())
// ตัวเลือกในช่องเลือกเวลา: ตามตัวกรอง + ค่าที่เลือกอยู่ตอนนี้ (เช่นตอนกดแก้ไข label เก่าที่ไม่อยู่ในตัวกรอง) เพื่อไม่ให้ช่องว่าง
const timeOpts = computed(() => [...new Set([...sortedTimes.value, form.from, form.to].filter(Boolean))].sort())
const coverAll = computed(() => (props.allTimes || props.times).filter(t => t >= form.from && t <= form.to).length)
const form = reactive({ id: '', cls: '', evidence: 'signal', note: '', range: false, from: '', to: '' })
const busy = ref(false), err = ref('')
const reset = () => { Object.assign(form, { id: '', cls: '', evidence: 'signal', note: '', range: false, from: props.rec?.t || '', to: props.rec?.t || '' }); err.value = '' }
watch(() => props.rec && props.rec.dv + '|' + props.rec.t, reset, { immediate: true })
// ตัวกรองซ้าย (สถานะ/ช่วงเวลา/โซน) -> label ช่วงเวลาครอบเฉพาะ capture ที่ผ่านตัวกรอง: จัดเป็นช่วง ๆ ตามลำดับ capture ทั้งหมดของเซนเซอร์
// capture ที่ถูกกรองออกขั้นกลางจะตัดช่วงให้ขาด (หนึ่งช่วง = หนึ่ง label) ; ตอนแก้ไข label เดิม (form.id) ไม่แยก
const allSorted = computed(() => [...new Set([...(props.allTimes || []), ...props.times])].sort())
const runs = computed(() => {
  const sel = new Set(sortedTimes.value.filter(t => t >= form.from && t <= form.to))
  const out = []; let open = null
  for (const t of allSorted.value) {
    if (t < form.from || t > form.to) continue
    if (sel.has(t)) { if (open) open.to = t; else { open = { from: t, to: t }; out.push(open) } } else open = null
  }
  return out
})
const inRange = computed(() => sortedTimes.value.filter(t => t >= form.from && t <= form.to).length)
const toLatest = () => { form.to = sortedTimes.value[sortedTimes.value.length - 1] || form.to }
const wholeDay = () => {
  const day = (props.rec?.t || '').slice(0, 10), ts = sortedTimes.value.filter(t => t.startsWith(day))
  if (ts.length) { form.from = ts[0]; form.to = ts[ts.length - 1] }
}

async function submit(cls) {
  if (!props.rec) return
  const c = String(cls ?? form.cls).trim()
  if (!c) { err.value = 'ยังไม่ได้ระบุชนิดความเสียหาย'; return }
  const from = form.range ? form.from : props.rec.t, to = form.range ? form.to : props.rec.t
  if (from > to) { err.value = 'ช่วงเวลาไม่ถูกต้อง (เริ่มหลังสิ้นสุด)'; return }
  const p = predFor(c), mdl = modelFor(c)
  busy.value = true; err.value = ''
  try {
    const spans = form.range && !form.id && runs.value.length ? runs.value : [{ from, to }]
    for (const sp of spans) {
      await props.dg.save({
        ...(form.id ? { id: form.id } : {}), dv: props.rec.dv, from: sp.from, to: sp.to, cls: c, evidence: form.evidence, note: form.note.trim(),
        saw: p?.label ? { label: p.label, p: p.p, model: mdl?.id || '' } : null,
      })
    }
    reset()
  } catch (e) { err.value = e.message || 'บันทึกไม่สำเร็จ' }
  finally { busy.value = false }
}
const save = () => submit()
const confirmModel = () => submit(pred.value.label)
const confirmFault = () => submit(fpred.value.label)
function edit(l) {
  Object.assign(form, { id: l.id, cls: l.cls, evidence: l.evidence, note: l.note || '', range: l.from !== l.to, from: l.from, to: l.to }); err.value = ''
}
async function del(l) {
  if (!window.confirm(`ลบ label “${l.cls}” (${fmtT(l.from)}${l.from !== l.to ? ' → ' + fmtT(l.to) : ''})?\nประวัติการลบยังเก็บไว้ในระบบ`)) return
  try { await props.dg.remove(l.id); if (form.id === l.id) reset() } catch (e) { err.value = e.message || 'ลบไม่สำเร็จ' }
}
</script>

<style scoped>
.dg { padding: 14px 18px; }
.sub-h { color: var(--mut); font: 400 12px var(--num); margin-left: 8px; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 18px; margin-top: 10px; }
section h3 { font: 600 13px var(--sans); margin: 0 0 8px; }
section h3 small { color: var(--mut); font-weight: 400; }
.mut { color: var(--mut); font-size: 12px; margin: 4px 0; }
.sm { font-size: 11px; }
.big { font: 600 24px var(--num); line-height: 1.2; }
.big small { font: 400 12px var(--num); color: var(--mut); margin-left: 4px; }
.big.unc { color: var(--mut); }
.big.bad { color: var(--warn); }
.top { list-style: none; margin: 10px 0 0; padding: 0; display: grid; gap: 5px; font-size: 12px; }
.top li { display: grid; grid-template-columns: minmax(80px, 1.2fr) 2fr 38px; gap: 8px; align-items: center; }
.top i, .meter { display: block; height: 6px; background: color-mix(in srgb, var(--mut) 22%, transparent); border-radius: 3px; position: relative; }
.top i b, .meter b { display: block; height: 100%; background: var(--acc); border-radius: 3px; }
.meter { margin: 10px 0; }
.meter b { background: var(--ok); }
.meter b.bad { background: var(--warn); }
.meter i { position: absolute; top: -3px; width: 2px; height: 12px; background: var(--fg); opacity: .55; }
.top em { font: normal 11px var(--num); color: var(--mut); text-align: right; }
dl { display: grid; grid-template-columns: 1fr auto; gap: 5px 12px; margin: 0; font-size: 12px; }
dt { color: var(--mut); } dd { margin: 0; font: 12px var(--num); text-align: right; }
.note { margin: 8px 0 0; padding: 7px 12px; border-left: 3px solid var(--acc); background: color-mix(in srgb, var(--acc) 8%, transparent); border-radius: 0 6px 6px 0; font-size: 12px; }
.note.warn { border-color: var(--warn); background: color-mix(in srgb, var(--warn) 9%, transparent); }
.tag { display: inline-block; font: 600 10px var(--sans); padding: 1px 7px; border-radius: 4px; border: 1px solid var(--ln); color: var(--mut); vertical-align: middle; }
.tag.exp { color: #b7791f; border-color: currentColor; margin-left: 8px; }
.tag.confirmed { color: var(--ok); border-color: currentColor; }
.cur { padding: 8px 10px; border: 1px solid var(--ln); border-radius: 8px; margin-bottom: 10px; display: grid; gap: 3px; }
.nt { font-size: 12px; white-space: pre-wrap; }
.frm { display: grid; gap: 9px; }
.f { display: grid; gap: 4px; font: 500 11px var(--sans); color: var(--mut); }
.f input, .f textarea, .rng select { font: 13px var(--sans); color: var(--fg); background: var(--bg); border: 1px solid var(--ln); border-radius: 6px; padding: 7px 10px; box-sizing: border-box; width: 100%; }
.f input:focus, .f textarea:focus { outline: 2px solid var(--acc); outline-offset: 1px; border-color: var(--acc); }
.radio { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 12px; }
.chk { font-size: 12px; } .chk input, .radio input { accent-color: var(--acc); }
.rng { display: grid; grid-template-columns: 1fr auto 1fr; gap: 6px; align-items: center; font-size: 12px; }
.rng .quick, .rng .mut { grid-column: 1 / -1; }
.quick { display: flex; gap: 6px; }
.quick button, .lnk { font: 500 11px var(--sans); color: var(--acc); background: none; border: 0; padding: 0; cursor: pointer; text-decoration: underline; }
.quick button { border: 1px solid var(--ln); border-radius: 5px; padding: 3px 9px; text-decoration: none; color: var(--fg); background: var(--card); }
.btns { display: flex; flex-wrap: wrap; gap: 8px; }
.btns .btn-p, .btns .btn-s { height: 34px; padding: 0 14px; font-size: 13px; }
.hint { margin: 0; color: var(--mut); font-size: 11px; }
.hist { margin-top: 14px; font-size: 12px; }
.hist summary { cursor: pointer; color: var(--mut); }
.hist ul { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 6px; }
.hist li { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: center; }
.hist a { color: var(--fg); text-decoration: none; } .hist a:hover { color: var(--acc); }
.lnk.del { color: var(--warn); }
</style>