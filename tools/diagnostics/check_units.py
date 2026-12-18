#!/usr/bin/env python3
"""ตรวจว่าไฟล์ raw เป็นหน่วยอะไร: เทียบ RMS ที่ ingest คำนวณจาก raw กับ arms (armsX/Y/Z) ที่เซนเซอร์รายงานเองใน SensorLogs.telemetryData
ใช้: python -m tools.diagnostics.check_units [บริษัท]      (ต้องรัน backend.pulling_meta และ backend.ingest มาก่อน)
อัตราส่วน ≈ 1      -> raw หน่วยเดียวกับ arms ของเซนเซอร์ (ตั้ง RAW_UNIT ใน src/utils/units.js ให้ตรงกับหน่วยของ arms เช่น 'm/s²')
อัตราส่วน ≈ 0.102  -> raw เป็น g (arms เป็น m/s²)  ->  RAW_UNIT = 'g'"""
import os, sys, json, statistics as st
from backend.ingest import meta_of, OUT, META

def load(p):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return None

cos = [sys.argv[1]] if len(sys.argv) > 1 else sorted(x[:-5] for x in os.listdir(OUT) if x.endswith('.json') and not x.startswith(('manifest', '_')))
allr = []
for co in cos:
    rows, logs = load(os.path.join(OUT, co + '.json')), (load(os.path.join(META, co, 'sensorlogs.json')) or {}).get('items', [])
    if not rows or not logs: print(f'[{co}] ข้าม (ไม่มีข้อมูล ingest หรือ sensorlogs)'); continue
    tel = {}
    for l in logs:
        t = l.get('telemetryData'); t = json.loads(t) if isinstance(t, str) else (t or {})
        mt = meta_of(t.get('file_name') or '')
        if mt and all(isinstance(t.get('arms' + a), (int, float)) for a in 'XYZ'): tel[(mt['dv'], mt['t'])] = [t['arms' + a] for a in 'XYZ']
    rs = [r['rms'][i] / tel[(r['dv'], r['t'])][i] for r in rows if (r['dv'], r['t']) in tel for i in range(3) if tel[(r['dv'], r['t'])][i] > 0]
    if rs: print(f'[{co}] จับคู่ {len(rs) // 3} captures  ratio(ingest rms / arms) มัธยฐาน = {st.median(rs):.3f}'); allr += rs
    else: print(f'[{co}] จับคู่ capture ไม่ได้')
if allr:
    m = st.median(allr)
    print(f'\nรวม: {m:.3f} ->', 'raw ≈ g (arms เป็น m/s²)' if 0.05 < m < 0.2 else 'raw หน่วยเดียวกับ arms (เช่น m/s²)' if 0.8 < m < 1.25 else 'ไม่เข้าเกณฑ์ ส่งผลนี้มาให้ดู')
