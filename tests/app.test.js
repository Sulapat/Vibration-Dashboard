import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import fs from 'node:fs'
import path from 'node:path'
import App from '../src/App.vue'

// จำลอง fetch ให้อ่านไฟล์จาก public/ (เหมือนที่เซิร์ฟเวอร์ static ให้)
beforeEach(() => {
  vi.stubGlobal('fetch', async (url, opt) => {
    if (opt?.method === 'POST') return { ok: true }
    const p = path.join('public', decodeURIComponent(url.split('?')[0]).replace(/^\.?\//, ''))
    if (!fs.existsSync(p)) return { ok: false, status: 404 }
    return { ok: true, json: async () => JSON.parse(fs.readFileSync(p, 'utf8')) }
  })
})

const setup = async () => { const w = mount(App, { attachTo: document.body }); await flushPromises(); return w }

describe('Vib-Guard dashboard', () => {
  it('โหลดบริษัทและแสดง KPI/ตาราง/กราฟ', async () => {
    const w = await setup()
    expect(w.find('h1').text()).toContain('TERAL_THAI')
    expect(w.findAll('option').map(o => o.text())).toContain('TERAL_THAI (131)')
    expect(w.findAll('.k').map(k => k.text())).toContain('131captures')
    expect(w.findAll('table tr')).toHaveLength(132)
    expect(w.findAll('polyline')).toHaveLength(3)
  })
  it('บริษัทที่ยังไม่มีข้อมูลแสดงข้อความว่าง', async () => {
    const w = await setup()
    await w.findAll('select')[0].setValue('MWA'); await flushPromises()
    expect(w.find('.empty').text()).toContain('ยังไม่มีข้อมูลของ MWA')
  })
  it('กรองวันที่จากปฏิทินและ sensor ได้', async () => {
    const w = await setup()
    await w.findAll('.datew button')[0].trigger('click')
    await w.find('.cg button.has').trigger('click')
    const day = w.findAll('table tr').length - 1
    expect(day).toBeGreaterThan(0); expect(day).toBeLessThan(131)
    await w.findAll('select')[1].setValue('WX3-2609-HA1FA1-0028')
    expect(w.findAll('table tr').length - 1).toBeLessThan(day)
  })
  it('คลิกแถวในตารางเปลี่ยน capture ของกราฟ และใส่ fs แล้วแกนเป็น Hz', async () => {
    const w = await setup()
    const cap = () => w.find('.cap').text()
    const before = cap()
    await w.findAll('table tr')[3].trigger('click')
    expect(cap()).not.toBe(before)
    const input = w.find('.ctl input'); await input.setValue('1000'); await input.trigger('change')
    expect(w.findAll('svg text').at(-1).text()).toBe('Hz')
  })
  it('แสดงแถบเตือนเมื่อวงจรดึงข้อมูลล้มเหลว และแสดงเวลาอัปเดต', async () => {
    const real = globalThis.fetch
    vi.stubGlobal('fetch', async (u, o) => u.includes('_status.json')
      ? { ok: true, json: async () => ({ ok: false, lastOk: '2026-10-05T10:00:00+07:00', steps: { login: 'ok', pull: 'ล้มเหลว: API ล่ม' } }) }
      : real(u, o))
    const w = await setup()
    expect(w.find('.alert').text()).toContain('API ล่ม')
    expect(w.text()).toContain('ข้อมูลอัปเดตล่าสุด')
  })
  it('แยกตามเครื่องจักร/มอเตอร์จากชื่อที่ตั้งไว้ และแสดงรหัสอุปกรณ์เต็ม', async () => {
    const real = globalThis.fetch
    const man = JSON.parse(fs.readFileSync('public/data/manifest.json', 'utf8'))
    const label = { 'WX3-2609-HA1FA1-0027': ['Pump A', 'Motor 1', 'DE'], 'WX3-2609-HA1FA1-0028': ['Pump A', 'Motor 1', 'NDE'], 'WX3-2609-HA1FA1-0029': ['Fan B', 'Motor 2', 'DE'] }
    man.companies.forEach(c => c.devices?.forEach(d => { const l = label[d.dv] || ['', '', '']; Object.assign(d, { machine: l[0], motor: l[1], position: l[2] }) }))
    vi.stubGlobal('fetch', async (u, o) => u.includes('manifest.json') ? { ok: true, json: async () => man } : real(u, o))
    const w = await setup()
    const opts = () => w.findAll('select')[2].findAll('option').map(o => o.text())
    expect(opts().some(t => t.startsWith('Pump A / Motor 1 DE — WX3-2609-HA1FA1-0027'))).toBe(true)
    await w.findAll('select')[1].setValue('Pump A')
    expect(opts()).toHaveLength(3)                                 // ทั้งหมด + 2 sensor ของ Pump A
    expect(w.text()).toContain('WX3-2609-HA1FA1-0028')
    await w.findAll('select')[1].setValue('__none')
    expect(opts().some(t => t.includes('0030'))).toBe(true)
    expect(w.text()).toContain('ยังไม่ได้ตั้งชื่อ')
  })
})
