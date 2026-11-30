import path from 'node:path'
import fs from 'node:fs'
const env = process.env
export function loadConfig({ needData = true } = {}) {
  const dataDir = env.DATA_DIR ? path.resolve(env.DATA_DIR) : ''
  if (needData && (!dataDir || !fs.existsSync(dataDir))) {
    console.error('ต้องตั้ง DATA_DIR ให้ชี้ไปโฟลเดอร์ข้อมูลที่ pipeline สร้าง (มี manifest.json) เช่น DATA_DIR=/srv/patineer/data'); process.exit(1)
  }
  return {
    dataDir,
    accountsDir: path.resolve(env.ACCOUNTS_DIR || 'server/var'),
    distDir: path.resolve(env.DIST_DIR || 'dist'),
    platform: env.PLATFORM_COMPANY || 'Patineer',
    port: Number(env.PORT || 8787),
    host: env.HOST || '127.0.0.1',
    secureCookie: env.INSECURE_COOKIE !== '1',
    trustProxy: env.TRUST_PROXY === '1',
    sessionHours: Number(env.SESSION_HOURS || 12),
  }
}
