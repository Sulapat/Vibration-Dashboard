"""สร้างข้อมูลจำลองรูปแบบเดียวกับ data/<บริษัท>.json (สเปกตรัม 3 แกน × 256 bin) ไว้ทดสอบวงจร ML โดยไม่ต้องมีข้อมูลจริง
ไม่ใช่ข้อมูลจริง -- อย่านำไปเทรนโมเดลใช้งาน   ใช้:  VG_ROOT=/tmp/demo python -m ml.demo_data"""
import json
import numpy as np
from ml import config

FS, RPM, NB = 1000.0, 1500.0, 256
FAULTS = ('Normal', 'Unbalance', 'Misalignment', 'Bearing - Outer race')
EXTRA_FAULTS = ('Normal', 'Bearing - Inner race', 'Electrical')      # เซนเซอร์ DV-E, DV-F (เปิดด้วย inner=True ; สองตัวเพื่อให้ทุกคลาสมีอย่างน้อย 2 episode ตอนทำ cross-validation)
BEARING = {'name': 'B1', 'bpfo': 3.58, 'bpfi': 5.42, 'bsf': 2.30, 'ftf': 0.38}   # หน่วย order (เท่าของความเร็วรอบ)


def spectrum(kind, rng, sev=1.0):
    k = (np.arange(NB) + .5) / NB * (FS / 2)
    f1 = RPM / 60
    p = np.abs(rng.normal(0, .02, (3, NB))) + 0.01 / (1 + k / 40)
    def peak(ax, f, a):
        for i in range(3 if ax is None else 1):
            j = int(round(f / (FS / 2 / NB) - .5)); p[i if ax is None else ax, max(0, j - 1):j + 2] += a * np.array([.4, 1, .4])[:len(p[0, max(0, j - 1):j + 2])]
    peak(None, f1, .08 * rng.uniform(.8, 1.2))
    if kind == 'Unbalance':
        peak(0, f1, 1.2 * sev); peak(2, f1, .9 * sev)
    elif kind == 'Misalignment':
        peak(1, f1, .9 * sev); peak(1, 2 * f1, 1.1 * sev); peak(0, 2 * f1, .4 * sev)
    elif kind == 'Looseness':
        peak(None, f1 * .5, .5 * sev)
        for m in (1, 2, 3, 4, 5):
            peak(None, m * f1, .6 * sev / m ** .3)
        p[:, :40] += np.abs(rng.normal(0, .15 * sev, (3, 40)))
    elif kind == 'Bearing - Inner race':
        for m in (5.42, 10.84):
            peak(None, m * f1, .35 * sev); peak(None, (m + 1) * f1, .15 * sev); peak(None, (m - 1) * f1, .15 * sev)   # BPFI + sideband ±1X
        p[:, 150:230] += np.abs(rng.normal(0, .06 * sev, (3, 80)))
    elif kind == 'Electrical':
        peak(None, 100.0, .7 * sev)                                                                              # 2 x 50 Hz
    elif kind == 'Bearing - Outer race':
        for m in (3.58, 7.16, 10.7):
            peak(None, m * f1, .35 * sev)
        p[:, 150:230] += np.abs(rng.normal(0, .12 * sev, (3, 80)))
    return p


def make(co='DEMO', n_per=60, seed=0, root=None, looseness=False, inner=False):
    rng = np.random.RandomState(seed)
    data, meta, devs, truth = [], {}, [], {}
    for s, dv in enumerate(('DV-A', 'DV-B', 'DV-C') + (('DV-D',) if looseness else ()) + (('DV-E', 'DV-F') if inner else ())):
        devs.append({'dv': dv, 'machine': 'Pump', 'motor': f'M{s}', 'specs': {'runningSpeed': RPM, 'bearingList': [BEARING]}})
        for fi, fault in enumerate({'DV-D': ('Looseness',), 'DV-E': EXTRA_FAULTS, 'DV-F': EXTRA_FAULTS}.get(dv, FAULTS)):
            for i in range(n_per // len(('a', 'b', 'c')) + 5):
                day = 1 + (s * 4 + fi) * 6 + i // 6
                t = f'2026-{1 + (day - 1) // 28:02d}-{(day - 1) % 28 + 1:02d}T{(i % 6) * 4:02d}:{rng.randint(0, 59):02d}'
                p = spectrum(fault, rng, sev=rng.uniform(.7, 1.3))
                rms = np.sqrt((p ** 2).sum(1)) / 4
                vel = rms * 1.1
                rec = {'dv': dv, 't': t, 'rms': rms.round(5).tolist(), 'peak': (rms * rng.uniform(3, 4.5, 3)).round(5).tolist(),
                       'kurt': (3 + rng.normal(0, .3, 3) + (3 if fault.startswith('Bearing') else 0)).round(3).tolist(), 'vel': vel.round(4).tolist(),
                       'p': p.round(5).tolist(), 'n': 8192}
                data.append(rec); meta[f'{dv}|{t}'] = {'sampleRate': FS}; truth[f'{dv}|{t}'] = fault
    root = root or config.DATA
    (root / 'meta').mkdir(parents=True, exist_ok=True)
    (root / f'{co}.json').write_text(json.dumps(data), encoding='utf-8')
    (root / 'meta' / f'{co}.json').write_text(json.dumps({'captures': meta}), encoding='utf-8')
    (root / 'manifest.json').write_text(json.dumps({'updated': '2026-01-01T00:00', 'companies': [{'name': co, 'count': len(data), 'devices': devs}]}), encoding='utf-8')
    return truth


if __name__ == '__main__':
    t = make(); print('สร้างข้อมูลจำลอง', len(t), 'captures ที่', config.DATA)
