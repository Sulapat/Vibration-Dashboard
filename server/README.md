# Patineer server — ล็อกอิน + สิทธิ์ต่อบริษัท

เซิร์ฟเวอร์ Node ตัวเดียว (ไม่ต้องติดตั้งแพ็กเกจ, Node 18+) ทำ 3 อย่าง
1. ล็อกอิน/เซสชัน (บริษัท + username + password)
2. เสิร์ฟข้อมูลเฉพาะบริษัทที่ผู้ใช้มีสิทธิ์ (`/api/data/...`) และเกณฑ์ ISO ต่อบริษัท (`/api/criteria/<บริษัท>`)
3. เสิร์ฟหน้าเว็บ (โฟลเดอร์ `dist` ที่ `vite build` สร้าง)

## Role
| Role | สิทธิ์ |
|---|---|
| `platform_admin` (บริษัท `Patineer`) | ทุกบริษัท, หน้า Admin overview, จัดการบริษัท/ผู้ใช้ |
| `company_admin` | บริษัทตัวเอง + แก้เกณฑ์ ISO |
| `viewer` | บริษัทตัวเอง ดูอย่างเดียว |

ตารางสิทธิอยู่ที่เดียว: `server/lib/auth.mjs` (`PERMS`). อยากให้ลูกค้าจัดการผู้ใช้เองภายหลัง เพิ่ม `'users.manage'` ให้ `company_admin` (โค้ดจำกัดขอบเขตบริษัทไว้แล้ว)

## ใช้งานบนเครื่อง (localhost)
```bash
# 1) ข้อมูลที่ pipeline สร้างต้องอยู่นอก public/ (ไม่งั้น vite คัดลอกเข้า dist แล้วใครก็โหลดได้ — เซิร์ฟเวอร์จะไม่ยอมเริ่มถ้าเจอ dist/data)
export DATA_DIR=/path/to/data          # โฟลเดอร์ที่มี manifest.json, <บริษัท>.json, meta/, lo/, _status.json
export INSECURE_COOKIE=1               # เฉพาะตอนพัฒนาบน http เท่านั้น

# 2) สร้างแอดมินคนแรก (ได้รหัสผ่านชั่วคราว ต้องเปลี่ยนตอนเข้าครั้งแรก)
node server/cli.mjs create-admin <username>

# 3) build หน้าเว็บ แล้วเริ่มเซิร์ฟเวอร์
npm run build
node server/index.mjs                  # http://127.0.0.1:8787
```
จากนั้นล็อกอินด้วย บริษัท=`Patineer` + username/รหัสที่ได้ → เข้า `#/users` สร้างบริษัทลูกค้า/ผู้ใช้ (หรือใช้ CLI: `add-company`, `add-user`, `reset`, `list`)

> CLI แก้ไฟล์บัญชีโดยตรง — **ถ้าเซิร์ฟเวอร์กำลังรันอยู่ ต้องรีสตาร์ตก่อนจึงเห็นผล** ใช้ CLI เฉพาะตอนตั้งต้น/กู้บัญชี ปกติทำผ่านหน้า `#/users`

### โหมดพัฒนา (vite dev) คู่กับเซิร์ฟเวอร์
เพิ่มใน `vite.config.js` ให้ `/api` วิ่งไปเซิร์ฟเวอร์ (ห้ามตั้ง `changeOrigin` — เซิร์ฟเวอร์เทียบ Origin กับ Host เพื่อกัน CSRF):
```js
server: { proxy: { '^/api/(?!rescan)': 'http://127.0.0.1:8787' } }   // /api/rescan ยังเป็นของ dev plugin เดิม (ถ้ามี)
```
และ **ย้าย/ลบ `public/data`** (vite dev เสิร์ฟ public/ ตรงๆ โดยไม่ผ่านการล็อกอิน; เว็บไม่ได้อ่านจากที่นั่นแล้ว)

## ตัวแปรแวดล้อม
| ตัวแปร | ค่าเริ่มต้น | หมายเหตุ |
|---|---|---|
| `DATA_DIR` | (บังคับ) | ข้อมูลจาก pipeline |
| `ACCOUNTS_DIR` | `server/var` | บัญชี/เกณฑ์/audit.log (สิทธิ์ไฟล์ 600) — **ห้าม commit, ต้อง backup** |
| `DIST_DIR` | `dist` | หน้าเว็บที่ build แล้ว |
| `SESSION_SECRET` | สุ่มเก็บในไฟล์บัญชี | ใช้ค่าจาก secret manager ตอนขึ้นจริง |
| `PORT` / `HOST` | `8787` / `127.0.0.1` | |
| `INSECURE_COOKIE=1` | ปิด | ปิด flag Secure ของคุกกี้ (dev เท่านั้น) |
| `TRUST_PROXY=1` | ปิด | เมื่อหลัง load balancer (อ่าน IP จาก X-Forwarded-For) |
| `SESSION_HOURS` | `12` | อายุเซสชัน |

## ทดสอบ
```bash
node --test server/test/cross-company.test.mjs
```
ครอบคลุม: บริษัท A เข้าข้อมูล/เกณฑ์/API แอดมินของ B ไม่ได้, path traversal, username ซ้ำข้ามบริษัท, ปิดบัญชี = เซสชันหลุดทันที, ล็อกอินผิดซ้ำถูกหน่วง, CSRF

## ย้ายขึ้น AWS (ภายหลัง)
ตรรกะสิทธิ์ (`app.mjs`, `lib/auth.mjs`) ใช้ได้เหมือนเดิม เปลี่ยนแค่ 2 ชั้นเก็บข้อมูล:
- `lib/store.mjs` (ไฟล์ JSON) → DynamoDB/RDS — คง interface เดิม (`findUser`, `addUser`, `getCriteria`, ...)
- `DATA_DIR` (โฟลเดอร์) → S3 bucket ปิดสาธารณะ (แทน `fs.createReadStream` ด้วย S3 GetObject ในฟังก์ชัน `serveData`)
- ตัวจำกัดการล็อกอินผิด (`fails` ใน `app.mjs`) อยู่ในหน่วยความจำ: ถ้ารันหลายอินสแตนซ์/Lambda ต้องย้ายไปเก็บร่วม (DynamoDB TTL หรือ Redis)
- ใส่ HTTPS ที่ ALB/CloudFront, ตั้ง `TRUST_PROXY=1`, เก็บ `SESSION_SECRET` ใน Secrets Manager
- ห้ามย้ายบัญชีที่สร้างตอนทดสอบบน localhost ไปใช้จริง — สร้างบัญชีลูกค้าจริงหลังขึ้นระบบ

## ข้อจำกัดที่ควรรู้ตอนนี้
- ยังไม่มี "ลืมรหัสผ่านด้วยตัวเอง" — ผู้ใช้ติดต่อทีมแอดมินให้รีเซ็ตในหน้า `#/users`
- ไม่มี 2FA/SSO
- ที่เก็บบัญชีเป็นไฟล์เดียว เหมาะกับหลักสิบ–ร้อยผู้ใช้บนเครื่องเดียว
