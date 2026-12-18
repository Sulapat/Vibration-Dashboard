// เริ่มเซิร์ฟเวอร์:  DATA_DIR=/srv/patineer/data node server/index.mjs
import path from 'node:path'
import { createApp } from './app.mjs'
import { loadConfig } from './lib/config.mjs'

const cfg = loadConfig()
const { server } = createApp(cfg)
server.listen(cfg.port, cfg.host, () => {
  console.log(`Patineer server  http://${cfg.host}:${cfg.port}`)
  console.log(`  ข้อมูล:  ${cfg.dataDir}\n  บัญชี:   ${cfg.accountsDir}\n  หน้าเว็บ: ${cfg.distDir}`)
  if (!cfg.secureCookie) console.log('  ⚠ INSECURE_COOKIE=1: ใช้เฉพาะตอนพัฒนาบน http เท่านั้น')
})
