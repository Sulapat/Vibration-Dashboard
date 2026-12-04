// คำสั่งเดียวสำหรับ deploy:  npm run serve
//   1) เตรียม Python (.venv) + ติดตั้งไลบรารี ML (ครั้งแรก/เมื่อ ml/requirements.txt เปลี่ยน)
//   2) build หน้าเว็บ แล้วลบ dist/data (ข้อมูลต้องผ่าน /api/data เท่านั้น)
//   3) เปิดเซิร์ฟเวอร์
//   4) ทำนายด้วยโมเดลใน models/ ในพื้นหลัง -> public/data/pred/<บริษัท>.json (รอบแรกทันที แล้วเช็กซ้ำทุก PREDICT_MINUTES นาที
//      ทำนายเฉพาะบริษัทที่ข้อมูลใหม่กว่าผลทำนาย หรือมีการเปลี่ยนโมเดลที่ใช้งาน)
// ใช้ได้ทั้ง cmd / PowerShell / Git Bash (ไม่พึ่ง bash หรือ pwd -W)
//
// ตัวเลือก:  --retrain-once (เทรนใหม่ถ้า label/ข้อมูลเปลี่ยน; เติม --force = เทรนเลย) · RETRAIN_MINUTES=60 = ให้ serve เทรนเองเป็นรอบ
// ตัวเลือก:  --setup-only (ติดตั้ง Python แล้วจบ) · --predict-once (ทำนายทุกบริษัทแล้วจบ) · --no-ml · --no-build
// ตัวแปรสภาพแวดล้อม:  DATA_DIR (ค่าเริ่มต้น public/data) · PORT/HOST (ของ server) · PREDICT_MINUTES (5; 0 = ทำนายแค่ตอนเริ่ม)
//   ML=0 ปิดส่วน ML · SKIP_BUILD=1 · VG_PYTHON=<python ที่ติดตั้ง deps เองแล้ว: ข้ามการสร้าง .venv> · VG_MODELS (ค่าเริ่มต้น ./models)
import { spawn, spawnSync } from 'node:child_process'
import crypto from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const env = process.env
const args = new Set(process.argv.slice(2))
const isWin = process.platform === 'win32'
const log = (...a) => console.log('[serve]', ...a)
const warn = (...a) => console.warn('[serve] ⚠', ...a)

const DATA_DIR = path.resolve(env.DATA_DIR || path.join(ROOT, 'public', 'data'))
const MODELS_DIR = path.resolve(env.VG_MODELS || path.join(ROOT, 'models'))
const RETRAIN_MIN = Number(env.RETRAIN_MINUTES || 0)      // เทรนใหม่เมื่อ label เปลี่ยน (ปิดเป็นค่าเริ่มต้น: เทรนกิน CPU) ; 0 = ไม่ทำเอง ใช้ npm run retrain
const PREDICT_MIN = env.PREDICT_MINUTES === undefined ? 5 : Number(env.PREDICT_MINUTES)
const ML_ON = env.ML !== '0' && !args.has('--no-ml')
const VENV = path.join(ROOT, '.venv')
const VENV_PY = path.join(VENV, isWin ? 'Scripts' : 'bin', isWin ? 'python.exe' : 'python')
const REQ = path.join(ROOT, 'ml', 'requirements.txt')

// ---- Python ----------------------------------------------------------------------------------
// scikit-learn 1.6.1 (ตรงกับที่เทรนโมเดล) + TensorFlow รองรับ Python 3.9–3.13
const PY_OK = v => v && v[0] === 3 && v[1] >= 9 && v[1] <= 13
function probe(cmd, pre = []) {
  const r = spawnSync(cmd, [...pre, '-c', 'import sys;print("%d.%d" % sys.version_info[:2])'], { encoding: 'utf8' })
  if (r.error || r.status !== 0) return null
  const v = String(r.stdout).trim().split('.').map(Number)
  return v.length === 2 && v.every(Number.isFinite) ? { cmd, pre, ver: v } : null
}
function findSystemPython() {
  const cands = isWin
    ? [['py', ['-3.12']], ['py', ['-3.11']], ['py', ['-3.13']], ['py', ['-3.10']], ['py', ['-3.9']], ['python', []], ['python3', []]]
    : [['python3.12'], ['python3.11'], ['python3.13'], ['python3.10'], ['python3.9'], ['python3'], ['python']]
  for (const [cmd, pre = []] of cands) { const p = probe(cmd, pre); if (p && PY_OK(p.ver)) return p }
  return null
}
const run = (cmd, a, opt = {}) => spawnSync(cmd, a, { stdio: 'inherit', cwd: ROOT, ...opt })

/** คืน path ของ python ที่พร้อมใช้ หรือ null (พร้อมแจ้งสาเหตุ) -- ไม่ throw เพื่อให้เว็บเปิดได้แม้ ML ใช้ไม่ได้ */
function ensurePython() {
  if (env.VG_PYTHON) {
    const p = probe(env.VG_PYTHON)
    if (!p) { warn(`VG_PYTHON=${env.VG_PYTHON} เรียกใช้ไม่ได้`); return null }
    log(`ใช้ Python จาก VG_PYTHON (${p.ver.join('.')}) -- ข้ามการสร้าง .venv/ติดตั้งไลบรารี`)
    return env.VG_PYTHON
  }
  if (!fs.existsSync(VENV_PY)) {
    const sys = findSystemPython()
    if (!sys) { warn('ไม่พบ Python 3.9–3.13 (ติดตั้งจาก python.org แล้วติ๊ก "Add to PATH" หรือใช้ py launcher) -- เปิดเว็บต่อโดยไม่มีผลทำนาย'); return null }
    log(`สร้าง .venv ด้วย Python ${sys.ver.join('.')} ...`)
    const r = run(sys.cmd, [...sys.pre, '-m', 'venv', VENV])
    if (r.status !== 0 || !fs.existsSync(VENV_PY)) { warn('สร้าง .venv ไม่สำเร็จ'); fs.rmSync(VENV, { recursive: true, force: true }); return null }
  }
  let want = ''
  try { want = crypto.createHash('sha1').update(fs.readFileSync(REQ)).digest('hex') } catch { warn(`ไม่พบ ${REQ}`); return null }
  const stamp = path.join(VENV, '.deps-hash')
  let have = ''; try { have = fs.readFileSync(stamp, 'utf8').trim() } catch { /* ยังไม่เคยติดตั้ง */ }
  if (have !== want) {
    log('ติดตั้งไลบรารี ML (ครั้งแรกใช้เวลาหลายนาที ดาวน์โหลดประมาณ 0.5 GB) ...')
    const r = run(VENV_PY, ['-m', 'pip', 'install', '--disable-pip-version-check', '-r', REQ])
    if (r.status !== 0) { warn('ติดตั้งไลบรารีไม่สำเร็จ -- เปิดเว็บต่อโดยไม่มีผลทำนาย (รันซ้ำเพื่อลองใหม่)'); return null }
    fs.writeFileSync(stamp, want)
  }
  return VENV_PY
}

function checkImports(py) {
  const r = spawnSync(py, ['-I', '-c', 'import numpy, scipy, joblib, sklearn, tensorflow; print(sklearn.__version__)'], { encoding: 'utf8' })
  if (r.status !== 0) { warn('Python เรียกไลบรารี ML ไม่ครบ (numpy/scipy/joblib/scikit-learn/tensorflow):\n' + String(r.stderr).split('\n').slice(-4).join('\n')); return false }
  return true
}

// ---- ทำนาย -----------------------------------------------------------------------------------
const mtime = f => { try { return fs.statSync(f).mtimeMs } catch { return 0 } }
function companies() {
  try { return (JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'manifest.json'), 'utf8')).companies || []).map(c => c && c.name).filter(Boolean) } catch { return [] }
}
/** บริษัทที่ควรทำนายใหม่: ยังไม่มีผล / ข้อมูลใหม่กว่าผล / โมเดลที่ใช้งาน (active.json) ใหม่กว่าผล */
function staleCompanies() {
  const act = mtime(path.join(MODELS_DIR, 'active.json'))
  return companies().filter(co => {
    const src = mtime(path.join(DATA_DIR, co + '.json')), out = mtime(path.join(DATA_DIR, 'pred', co + '.json'))
    return src > 0 && (!out || src > out || act > out)
  })
}

let child = null, busy = false
function predict(py, cos) {
  return new Promise(resolve => {
    busy = true
    const t0 = Date.now()
    log(`ทำนาย: ${cos.join(', ')}`)
    child = spawn(py, ['-m', 'ml.predict', ...cos.flatMap(c => ['--company', c])], {
      cwd: ROOT, windowsHide: true,
      env: { ...env, VG_ROOT: ROOT, VG_DATA: DATA_DIR, VG_MODELS: MODELS_DIR, PYTHONIOENCODING: 'utf-8', PYTHONUNBUFFERED: '1', TF_CPP_MIN_LOG_LEVEL: '2', TF_ENABLE_ONEDNN_OPTS: '0' },
    })
    const pipe = s => { let buf = ''; s.setEncoding('utf8'); s.on('data', d => { buf += d; const L = buf.split(/\r?\n/); buf = L.pop(); L.filter(Boolean).forEach(l => console.log('[ml]', l)) }) }
    pipe(child.stdout); pipe(child.stderr)
    child.on('error', e => { warn('รัน ml.predict ไม่ได้:', e.message); busy = false; child = null; resolve(false) })
    child.on('close', code => {
      busy = false; child = null
      if (code === 0) log(`ทำนายเสร็จ (${((Date.now() - t0) / 1000).toFixed(0)} วินาที)`); else warn(`ml.predict จบด้วยรหัส ${code} -- จะลองใหม่รอบถัดไป`)
      resolve(code === 0)
    })
  })
}

let retraining = false
/** python -m ml.retrain : เทรนใหม่เฉพาะเมื่อ label/ข้อมูลเปลี่ยน (รู้จากลายนิ้วมือใน models/state.json) แล้วทำนายใหม่ให้เอง */
function retrain(py, extra = []) {
  return new Promise(resolve => {
    if (retraining) return resolve(false)
    retraining = true
    const t0 = Date.now()
    log('ตรวจ/เทรนโมเดลใหม่ (ml.retrain) ...')
    const child = spawn(py, ['-m', 'ml.retrain', ...extra], {
      cwd: ROOT, windowsHide: true,
      env: { ...env, VG_ROOT: ROOT, VG_DATA: DATA_DIR, VG_MODELS: MODELS_DIR, PYTHONIOENCODING: 'utf-8', PYTHONUNBUFFERED: '1', TF_CPP_MIN_LOG_LEVEL: '2', TF_ENABLE_ONEDNN_OPTS: '0' },
    })
    const pipe = s => { let buf = ''; s.setEncoding('utf8'); s.on('data', d => { buf += d; const L = buf.split(/\r?\n/); buf = L.pop(); L.filter(Boolean).forEach(l => console.log('[retrain]', l)) }) }
    pipe(child.stdout); pipe(child.stderr)
    child.on('error', e => { warn('รัน ml.retrain ไม่ได้:', e.message); retraining = false; resolve(false) })
    child.on('close', code => { retraining = false; if (code === 0) log(`ml.retrain เสร็จ (${((Date.now() - t0) / 1000).toFixed(0)} วินาที)`); else warn(`ml.retrain จบด้วยรหัส ${code}`); resolve(code === 0) })
  })
}

function startPredictLoop(py) {
  const tick = async () => {
    if (busy) return
    const cos = staleCompanies()
    if (cos.length) await predict(py, cos)
  }
  tick()
  if (PREDICT_MIN > 0) { setInterval(tick, PREDICT_MIN * 60_000); log(`เช็กข้อมูลใหม่เพื่อทำนายทุก ${PREDICT_MIN} นาที`) }
}

// ---- build + server --------------------------------------------------------------------------
function build() {
  if (env.SKIP_BUILD !== '1' && !args.has('--no-build')) {
    const vite = path.join(ROOT, 'node_modules', 'vite', 'bin', 'vite.js')
    if (!fs.existsSync(vite)) { console.error('[serve] ยังไม่ได้ติดตั้งแพ็กเกจเว็บ -- รัน npm install ก่อน'); process.exit(1) }
    log('build หน้าเว็บ ...')
    const r = run(process.execPath, [vite, 'build'])
    if (r.status !== 0) { console.error('[serve] build ไม่สำเร็จ'); process.exit(r.status || 1) }
  }
  fs.rmSync(path.join(ROOT, 'dist', 'data'), { recursive: true, force: true })   // server ปฏิเสธเริ่มถ้า dist/data มีอยู่ (กันข้อมูลหลุดสาธารณะ)
}

function stopChild() { if (child && !child.killed) { try { child.kill() } catch { /* ไม่เป็นไร */ } } }
process.on('exit', stopChild)
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { stopChild(); process.exit(0) })

// ---- main ------------------------------------------------------------------------------------
if (!fs.existsSync(DATA_DIR)) { console.error(`[serve] ไม่พบโฟลเดอร์ข้อมูล ${DATA_DIR} (ตั้ง DATA_DIR หรือรัน npm run ingest)`); process.exit(1) }
log(`ข้อมูล: ${DATA_DIR}`)

let py = null
if (ML_ON) {
  if (!fs.existsSync(path.join(MODELS_DIR, 'active.json'))) warn(`ไม่พบ ${path.join(MODELS_DIR, 'active.json')} -- ไม่มีโมเดลที่ใช้งาน เว็บจะเปิดโดยไม่มีผลทำนาย`)
  else {
    py = ensurePython()
    if (py && !checkImports(py)) py = null
  }
} else log('ปิดส่วน ML (ML=0 / --no-ml)')

if (args.has('--setup-only')) { console.log(py ? '[serve] ✓ Python/ML พร้อมใช้งาน' : '[serve] ✗ Python/ML ยังไม่พร้อม (ดูข้อความด้านบน)'); process.exit(py ? 0 : 1) }
if (args.has('--predict-once')) {
  if (!py) process.exit(1)
  process.exit((await predict(py, companies())) ? 0 : 1)
}

if (args.has('--retrain-once')) {
  if (!py) process.exit(1)
  process.exit((await retrain(py, args.has('--force') ? ['--force'] : [])) ? 0 : 1)
}

build()
env.DATA_DIR = DATA_DIR
if (py) { env.VG_LABEL_PY = py; env.VG_ROOT = ROOT }      // ให้ server/app.mjs เปิด /api/labels (เรียก ml.label_cli ด้วย Python ตัวนี้)
await import(pathToFileURL(path.join(ROOT, 'server', 'index.mjs')).href)
if (py) startPredictLoop(py)
if (py && RETRAIN_MIN > 0) { setTimeout(() => retrain(py), 60_000).unref(); setInterval(() => retrain(py), RETRAIN_MIN * 60_000).unref(); log(`จะตรวจ/เทรนโมเดลใหม่ทุก ${RETRAIN_MIN} นาที`) }
