# Vib-Guard Dashboard (Vue 3 + Vite)

## โครงสร้าง
```
index.html                 จุดเข้า (Vite)
vite.config.js             ตั้งค่า Vite (+ ปลั๊กอิน /api/rescan ตอน dev)
backend/                   โค้ด Python สำหรับดึงข้อมูลและประมวลผล
  runner.py                วงจร login → pull → ingest
  login.py                 ล็อกอินและจัดการ token
  pulling_api.py           ดึงข้อมูลจาก API
  pulling_meta.py          ดึงข้อมูล metadata จาก API
  ingest.py                อ่าน raw/<บริษัท>/** -> public/data/*.json
  meta_fields.py           จับคู่ชื่อ field ของ metadata
tools/diagnostics/         เครื่องมือวิเคราะห์ข้อมูลสำหรับผู้พัฒนา
  diagnose.py              ตรวจโครงสร้างไฟล์ raw
  check_units.py           ตรวจหน่วยของข้อมูล
  any_check.py             ตรวจสอบ metadata เพิ่มเติม
archive/                   เก็บสำรอง source และผล build เก่า
  source-backup/           สำเนา src และไฟล์ zip สำรอง
  build-output/            ผล build เก่า (ไม่ใช้รัน runtime)
config/                    การตั้งค่าระบบและชื่อเครื่องจักร
data/                      ข้อมูลผลลัพธ์/สถานะที่ใช้ขณะรัน
meta/                      metadata ดิบจาก API
raw/<บริษัท>/              วางโฟลเดอร์ export ของแต่ละบริษัทที่นี่ (zip / csv.gz / csv)
public/data/               ผลลัพธ์จาก ingest (manifest.json + <บริษัท>.json)
server/                    API server (Node.js)
ml/                        pipeline วิเคราะห์และทำนายด้วย machine learning
src/
  main.js                  mount แอป
  App.vue                  หน้าหลัก (template + script + style)
  api.js                   โหลดข้อมูล JSON
  composables/useDashboard.js   state/logic ทั้งหมด
  components/              CalendarPicker · SpectrumChart · KpiCards · CaptureTable  (.vue: template / script / style แยกส่วน)
  utils/                   format.js · axis.js · constants.js
  assets/main.css          CSS ส่วนกลาง (ธีม, layout)
tests/app.test.js          ทดสอบด้วย vitest
```

## เริ่มต้น (ต้องมี Node 18+ และ Python 3 + numpy)
```
npm install
pip install numpy
npm run ingest      # สร้าง public/data จาก raw/
npm run dev         # http://localhost:5173  (ปุ่ม ↻ อัปเดตข้อมูล สั่งสแกน raw/ ได้)
npm test
```
เครื่องมือวิเคราะห์สำหรับผู้พัฒนา (รันจาก root ของโปรเจกต์):
```
python -m tools.diagnostics.diagnose MWA
python -m tools.diagnostics.check_units MWA
```

## รัน API server ในเครื่อง (พอร์ต 8787)
`server/index.mjs` เสิร์ฟหน้าเว็บจาก `dist/` ไม่ได้เสิร์ฟจาก `src/` ดังนั้นให้ build ใหม่หลังแก้หน้าเว็บ และก่อนเริ่ม server:
```sh
npm run build
export DATA_DIR="$(pwd -W)/public/data"
echo "$DATA_DIR"
node -e "console.log(require('fs').existsSync(process.env.DATA_DIR))" # ต้องได้ true
node server/index.mjs
```
จากนั้นเปิด http://127.0.0.1:8787

## เพิ่มบริษัท / ข้อมูลใหม่
สร้าง `raw/ชื่อบริษัท/` → วางโฟลเดอร์ export ข้างใน → `npm run ingest` (หรือกดปุ่ม ↻ ตอน dev)
ประมวลผลเฉพาะไฟล์ใหม่ · `python -m backend.ingest --full` = ทำใหม่ทั้งหมด

## ขึ้นเว็บจริง
```
npm run build:all   # ingest + build -> dist/
```
อัปโหลดโฟลเดอร์ `dist/` ไปโฮสต์ static ใดก็ได้ (Nginx, Netlify, Vercel, S3, GitHub Pages)
- ข้อมูลอยู่ใน `dist/data/` แยกจากโค้ด: อัปเดตข้อมูลรายวันแค่รัน `python -m backend.ingest` แล้วอัปโหลด `data/` ทับ ไม่ต้อง build ใหม่
- ติดตั้งในโฟลเดอร์ย่อย: `npx vite build --base=/vib/`
- บนโฮสต์จริงปุ่ม ↻ จะเป็น "โหลดใหม่" (ดึงข้อมูลล่าสุด) ไม่สแกน raw/ — ถ้าต้องการให้สแกนได้ ต้องมีเซิร์ฟเวอร์ที่รัน `backend.ingest` เอง
- ไฟล์ raw/ ขนาดใหญ่ไม่ต้องอัปขึ้น git/โฮสต์ (.gitignore ตั้งไว้แล้ว)

## ค่าที่คำนวณ
RMS = √mean(x²) · Peak = max|x| · Kurtosis (Pearson) · สเปกตรัม 256 bin = FFT + Hann window, ตัด DC, max ต่อกลุ่ม 184 bin

## รันอัตโนมัติบน Synology (วงจร login → pulling_api → ingest → dashboard)
```
backend/login.py ─▶ backend/pulling_api.py ─▶ backend/ingest.py ─▶ data/*.json ─▶ Dashboard (nginx)
   ▲                                                         │ (ตรวจข้อมูลใหม่เองทุก 5 นาที)
   └──────────── backend/runner.py วนทุก 3 ชม. 50 นาที ◀──────┘
```
- `backend/runner.py` login ใหม่ทุกรอบ (ต่ออายุ token) → ดึงข้อมูล → ingest → เขียน `data/_status.json` แล้วรอรอบถัดไป ถ้ารอบไหนพลาดจะลองใหม่ใน 10 นาที (ถ้าพลาดติดกันจะรอนานขึ้นเรื่อยๆ)
- ไม่ต้อง build Vite ใหม่ทุกรอบ: ingest เขียนไฟล์ลง `data/` ที่ nginx เสิร์ฟ และหน้าเว็บโหลดข้อมูลใหม่เอง
- ข้อมูลที่ให้ login อยู่ใน `.env` เท่านั้น (ไม่อยู่ในโค้ดแล้ว)

### ขั้นตอน (DSM 7.2+ / Container Manager)
1. คัดลอกโฟลเดอร์โปรเจกต์ขึ้น NAS เช่น `/volume1/docker/vib-guard`
2. `cp .env.example .env` แล้วกรอก `VG_COMPANY / VG_USER / VG_PASS`
3. (ถ้ามีข้อมูลเดิม) คัดลอก `public/data/*` ไปไว้ใน `data/` และ `raw/` เดิมไปไว้ใน `raw/`
4. Container Manager → Project → Create → เลือกโฟลเดอร์นั้น (ใช้ `docker-compose.yml`) → Build/Start
   (หรือ SSH: `cd /volume1/docker/vib-guard && sudo docker compose up -d --build`)
5. เปิด `http://IP-ของ-NAS:8080` · ดู log ด้วย `sudo docker compose logs -f worker`

### ข้อควรระวัง
- **ใส่รหัสผ่านหน้าเว็บก่อนเปิดออกอินเทอร์เน็ต** (ข้อมูลลูกค้าหลายบริษัท): ใช้ Reverse Proxy + HTTPS ของ DSM หรือเปิด basic auth ใน `nginx.conf`
- ไฟล์ดิบใน `raw/` โตต่อเนื่อง (ราวร้อย MB ต่อรอบ) ตั้ง `RAW_KEEP_DAYS` ถ้าพื้นที่ไม่พอ
- ถ้า login ไม่ผ่าน ดูภาพ `state/login_debug.png`
- รหัสผ่านเดิมเคยอยู่ในไฟล์ `login.py` ที่ส่งผ่านแชท ควรเปลี่ยนรหัสผ่านใหม่

## ตั้งชื่อเครื่องจักร / มอเตอร์ของแต่ละ sensor
รหัสอุปกรณ์เต็ม (เช่น `WX3-2609-HA1FA1-0027`) แสดงในหน้าเว็บอยู่แล้ว แต่ระบบไม่รู้เองว่า sensor ตัวไหนติดกับเครื่องไหน จึงให้ตั้งชื่อในไฟล์ `config/sensors.json`
(`backend/ingest.py` เพิ่มอุปกรณ์ใหม่ลงไฟล์นี้ให้อัตโนมัติพร้อมช่องว่าง คุณแค่เปิดมากรอก):
```json
{ "TERAL_THAI": { "WX3-2609-HA1FA1-0027": { "machine": "ปั๊ม A", "motor": "Motor 1", "position": "DE" } } }
```
แล้วรัน `python -m backend.ingest` (หรือรอรอบถัดไปของ runner) หน้าเว็บจะมีตัวกรอง **machine** และ sensor จะแสดงเป็น "ปั๊ม A / Motor 1 DE — รหัสอุปกรณ์"
ถ้าไฟล์พิมพ์ผิดรูปแบบ JSON ระบบจะข้ามและไม่แก้ไฟล์ให้
หาชื่อจาก API อัตโนมัติ: รัน `python -m backend.pulling_api --queries` เพื่อดูรายการ query ทั้งหมดของ API ว่ามีข้อมูลเครื่องจักร/อุปกรณ์ให้ดึงหรือไม่
