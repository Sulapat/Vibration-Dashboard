// เครื่องมือบรรทัดคำสั่ง (ใช้ตั้งแอดมินคนแรก / กู้บัญชี)
//   node server/cli.mjs create-admin <username>          สร้างแอดมินทีม (บริษัท Patineer)
//   node server/cli.mjs add-company <ชื่อบริษัท>
//   node server/cli.mjs add-user <บริษัท> <username> [company_admin|viewer]
//   node server/cli.mjs reset <บริษัท> <username>        ออกรหัสผ่านชั่วคราวใหม่
//   node server/cli.mjs list
import { loadConfig } from './lib/config.mjs'
import { createStore } from './lib/store.mjs'
import { hashPassword, genPassword } from './lib/auth.mjs'

const cfg = loadConfig({ needData: false })
const store = createStore(cfg.accountsDir, { platform: cfg.platform })
const [cmd, a, b, c] = process.argv.slice(2)
const done = (u, pw) => console.log(`\n  บริษัท:   ${u.company}\n  username: ${u.username}\n  รหัสผ่านชั่วคราว: ${pw}\n  (ต้องเปลี่ยนรหัสผ่านตอนล็อกอินครั้งแรก — เห็นรหัสนี้ครั้งเดียว)\n`)

async function addUser(company, username, role) {
  const co = store.companyByName(company); if (!co) { console.error('ไม่พบบริษัท: ' + company); process.exit(1) }
  if (store.findUser(co.name, username)) { console.error('มี username นี้แล้ว'); process.exit(1) }
  const pw = genPassword()
  done(store.addUser({ company: co.name, username, role, hash: await hashPassword(pw), mustChange: true }), pw)
}
if (cmd === 'create-admin' && a) await addUser(cfg.platform, a, 'platform_admin')
else if (cmd === 'add-company' && a) { if (store.companyByName(a)) console.error('มีแล้ว'); else { store.addCompany(a); console.log('เพิ่มบริษัท ' + a) } }
else if (cmd === 'add-user' && a && b) await addUser(a, b, c || 'viewer')
else if (cmd === 'reset' && a && b) {
  const u = store.findUser(a, b); if (!u) { console.error('ไม่พบผู้ใช้'); process.exit(1) }
  const pw = genPassword(); store.update(u, { hash: await hashPassword(pw), mustChange: true, disabled: false, ver: u.ver + 1 }); done(u, pw)
} else if (cmd === 'list') {
  for (const co of store.companies()) { console.log(co.name + (co.platform ? ' (ทีมแอดมิน)' : '')); for (const u of store.users(co.name)) console.log(`   ${u.username}  ${u.role}${u.disabled ? '  [ปิดใช้งาน]' : ''}`) }
} else console.log(process.argv[1] + ' — ดูคำสั่งที่ต้นไฟล์')
