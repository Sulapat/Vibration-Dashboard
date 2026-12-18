import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { spawn } from 'node:child_process'

// POST /api/rescan -> รัน backend.ingest (ใช้ตอน dev/preview บนเครื่องที่มี Python เท่านั้น)
const rescan = () => {
  const handler = (req, res) => {
    if (req.method !== 'POST') { res.statusCode = 405; return res.end() }
    const py = spawn(process.platform === 'win32' ? 'python' : 'python3', ['-m', 'backend.ingest'], { stdio: 'inherit' })
    py.on('error', () => { res.statusCode = 500; res.end('{"ok":false}') })
    py.on('close', c => { res.statusCode = c ? 500 : 200; res.end(JSON.stringify({ ok: !c })) })
  }
  return {
    name: 'vib-guard-rescan',
    configureServer(s) { s.middlewares.use('/api/rescan', handler) },
    configurePreviewServer(s) { s.middlewares.use('/api/rescan', handler) },
  }
}

export default defineConfig({
  // ขึ้นโฮสต์ในโฟลเดอร์ย่อย (เช่น /vib/) ให้ build ด้วย: npx vite build --base=/vib/
  plugins: [vue(), rescan()],
  test: { environment: 'jsdom' },
})
