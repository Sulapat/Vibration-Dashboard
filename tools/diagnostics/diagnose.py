#!/usr/bin/env python3
"""ตรวจโครงสร้างไฟล์ใน raw/<บริษัท> ที่ ingest อ่านไม่ได้:  python -m tools.diagnostics.diagnose MWA
พิมพ์สรุปโครงสร้าง + README + หัวไฟล์ manifest.csv + ตัวอย่างไฟล์ข้อมูล (ไม่มีรหัสผ่านใดๆ) ให้คัดลอกส่งต่อได้"""
import os, sys, re, gzip
from collections import Counter
from backend import ingest

co = sys.argv[1] if len(sys.argv) > 1 else input('ชื่อบริษัท (โฟลเดอร์ใน raw/): ').strip()
base = os.path.join(ingest.RAW, co)
files = sorted(os.path.join(dp, f) for dp, _, fs in os.walk(base) for f in fs)
rel = lambda p: os.path.relpath(p, base).replace(os.sep, '/')
ext = lambda p: '.csv.gz' if p.lower().endswith('.csv.gz') else (os.path.splitext(p)[1].lower() or '(ไม่มีนามสกุล)')

print(f'== {co}: {len(files)} ไฟล์ ==')
print('นามสกุล:', dict(Counter(ext(p) for p in files)))
print('ไฟล์ที่ชื่อตรงรูปแบบที่ ingest อ่านได้:', sum(1 for p in files if ingest.meta_of(p)))
print('\n-- ตัวอย่างพาธ (สูงสุด 12) --')
for p in files[:12]: print(f'{rel(p)}  [{os.path.getsize(p)} bytes]')

for name in ('README.txt', 'manifest.csv'):
    hit = next((p for p in files if os.path.basename(p).lower() == name.lower()), None)
    if hit:
        print(f'\n-- {rel(hit)} (ส่วนต้น) --')
        print(open(hit, encoding='utf-8', errors='replace').read(2500 if name.startswith('README') else 800))

data = next((p for p in files if '/captures/' in rel(p).lower() or ingest.meta_of(p)), None)
if data:
    print(f'\n-- ตัวอย่างไฟล์ข้อมูล: {rel(data)} --')
    b = open(data, 'rb').read(4096)
    if b[:2] == b'\x1f\x8b':
        try: b = gzip.open(data, 'rb').read(400); print('(gzip) ',end='')
        except Exception as e: print('gzip เปิดไม่ได้:', e)
    print(repr(b[:400]))