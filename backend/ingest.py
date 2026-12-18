#!/usr/bin/env python3
"""Vib-Guard ingest: อ่านโฟลเดอร์ raw/<บริษัท>/**  (zip / csv.gz / csv) -> data/<บริษัท>.json + data/manifest.json
ใช้: python -m backend.ingest            (ข้ามไฟล์ที่เคยประมวลผลแล้ว)
     python -m backend.ingest --full     (ประมวลผลใหม่ทั้งหมด)
     python -m backend.ingest --full --only MWA   (ประมวลผลใหม่เฉพาะบริษัท MWA)
ข้อมูลเสริม (sample rate / battery / สเปกมอเตอร์ ฯลฯ): อ่านจาก meta/<บริษัท>/ ที่ pulling_meta.py ดึงไว้ -> data/meta/<บริษัท>.json + manifest[].devices[].specs/telemetry"""
import sys, os, io, re, json, gzip, zlib, struct, zipfile, time
from datetime import datetime, timezone
from collections import Counter
import numpy as np
from .meta_fields import canon, flatten, _val

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.environ.get('VG_RAW') or os.path.join(ROOT, 'raw')
OUT = os.environ.get('VG_DATA') or os.path.join(ROOT, 'public', 'data')   # โฟลเดอร์ที่เว็บอ่าน
STATE = os.environ.get('VG_STATE') or ROOT
CONFIG = os.environ.get('VG_CONFIG') or os.path.join(ROOT, 'config')
META = os.environ.get('VG_META') or os.path.join(ROOT, 'meta')    # ข้อมูลดิบจาก pulling_meta.py: meta/<บริษัท>/<entity>.json
SENSORS_P = os.path.join(CONFIG, 'sensors.json')   # ตั้งชื่อ: บริษัท -> รหัสอุปกรณ์ -> machine/motor/position
LABELS = ('machine', 'motor', 'position')
NB, GRP = 256, 184          # สเปกตรัม 256 bin (กลุ่มละ 184 bin ของ FFT, ค่า max)
FS = float(os.environ.get('VG_FS') or 15360)   # sample rate (Hz) ที่ใช้คำนวณความเร็ว -- ต้องตรงกับเซนเซอร์ (ดูคำเตือนหลัง meta ถ้าไม่ตรง)
LO_NB, LO_G = 256, 12       # สเปกตรัมละเอียดย่านต่ำ: 256 จุด จุดละ 12 bin ของ FFT (≈ 2 Hz/จุด ครอบคลุม ~0–500 Hz เมื่อ 15,360 Hz) -> data/lo/<บริษัท>.json (เว็บโหลดเมื่อซูมเข้าย่านต่ำ)
VBAND = (10.0, 1000.0)      # ย่านความถี่ของ velocity RMS ตาม ISO 10816-3 (Hz)
JUNK_DIRS = ('@', '#')     # โฟลเดอร์ระบบของ NAS (Synology @eaDir, #recycle) ไม่ใช่ข้อมูล
NAME = re.compile(r'(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})_(.+?)\.csv(\.gz)?$')

def g3(v): return float(f'{v:.3g}')

def dump(obj, path, **kw):
    """เขียนไป .tmp แล้วค่อยสลับ เพื่อไม่ให้เว็บอ่านไฟล์ที่เขียนค้างครึ่งเดียว"""
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(obj, f, **kw)
    os.replace(tmp, path)

def dump_lo(path, los):
    """เขียน data/lo/<บริษัท>.json = {g, nb, items: {"อุปกรณ์|เวลา": [[X...],[Y...],[Z...]]}} (ค่าแต่ละรายการเป็นสตริง JSON อยู่แล้ว ประหยัดหน่วยความจำ)"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('{"g":%d,"nb":%d,"items":{' % (LO_G, LO_NB))
        f.write(','.join(json.dumps(k) + ':' + v for k, v in los.items()))
        f.write('}}')
    os.replace(tmp, path)

def apply_sensor_labels(manifest):
    """ใส่ชื่อเครื่องจักร/มอเตอร์จาก config/sensors.json ลง manifest และเพิ่มอุปกรณ์ใหม่ลงไฟล์ให้ไปกรอกชื่อ"""
    cfg, ok = {}, True
    if os.path.exists(SENSORS_P):
        try: cfg = json.load(open(SENSORS_P, encoding='utf-8'))
        except Exception as e: ok = False; print(f'  ! อ่าน config/sensors.json ไม่ได้ ({e}) -> ไม่แก้ไฟล์นี้')
    added = 0
    for m in manifest:
        c = cfg.setdefault(m['name'], {})
        for d in m['devices']:
            if d['dv'] not in c: c[d['dv']] = dict.fromkeys(LABELS, ''); added += 1
            d.update({k: str(c[d['dv']].get(k, '') or '') for k in LABELS})
            an = d.get('apiNames') or {}                         # ช่องที่ config ยังว่าง -> ใช้ชื่อจาก Vib-Guard API (ไม่เขียนลง config)
            if not d['machine']: d['machine'] = str(an.get('machine') or '')
            if not d['motor']: d['motor'] = str(an.get('equipment') or '')
    if ok and (added or not os.path.exists(SENSORS_P)):
        os.makedirs(CONFIG, exist_ok=True); dump(cfg, SENSORS_P, indent=2, ensure_ascii=False)
        if added: print(f'  + เพิ่มอุปกรณ์ใหม่ {added} ตัวใน config/sensors.json (เปิดไฟล์แล้วกรอก machine / motor / position)')

def _meta_items(co, ent):
    try: return json.load(open(os.path.join(META, co, ent + '.json'), encoding='utf-8')).get('items') or []
    except Exception: return []

def _strings(rec):
    return [v for _, v in flatten(rec) if isinstance(v, str) and v]

def _epoch(s):
    """ISO-8601 (มี Z หรือ offset ก็ได้) -> epoch วินาที ; อ่านไม่ได้ = None"""
    try:
        d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except Exception:
        return None

ALERT_KEEP_DAYS = 7      # เก็บ alert ย้อนหลังกี่วันลงใน manifest (เว็บใช้นับ "Alarms 24h")

def alert_names(alerts):
    """sensorsID -> {sensor, equipment, machine} จาก AlertLogs (ใช้ชื่อล่าสุดที่ไม่ว่าง) -- ชื่อสำรองเมื่อ query machines/equipments ไม่ให้ชื่อ"""
    out = {}
    for a in sorted(alerts, key=lambda r: str(r.get('createdAt') or ''), reverse=True):
        sid = str(a.get('sensorsID') or '')
        if not sid: continue
        e = out.setdefault(sid, {})
        for k, f in (('sensor', 'sensorName'), ('equipment', 'equipmentName'), ('machine', 'machineName')):
            if a.get(f) and k not in e: e[k] = a[f]
    return out

def attach_meta(m):
    """รวมข้อมูลจาก pulling_meta.py เข้า manifest (ราย device: specs + telemetry) และเขียน data/meta/<บริษัท>.json (ราย capture)
    ไม่มีโฟลเดอร์ meta/<บริษัท> -> ข้ามเงียบ ๆ (ระบบเดิมทำงานเหมือนเดิม)"""
    co = m['name']
    sens, eqs, mcs, caps, alerts = (_meta_items(co, e) for e in ('sensors', 'equipments', 'machines', 'sensorlogs', 'alertlogs'))
    if not (sens or eqs or mcs or caps or alerts): return
    al_names = alert_names(alerts)
    by = lambda lst: {str(r['id']): r for r in lst if r.get('id')}
    eq_by, mc_by = by(eqs), by(mcs)
    idx = {}                                           # ค่า string ใดๆ ของ sensor -> record (ใช้จับคู่กับรหัสอุปกรณ์ dv)
    for r in sens:
        for v in _strings(r): idx.setdefault(v, r)
    def find(dv):
        if dv in idx: return idx[dv]
        return next((r for k, r in idx.items() if len(k) >= 8 and (k in dv or dv in k)), None)
    linked, sid2dv = 0, {}
    for d in m['devices']:
        s = find(d['dv'])
        if not s: continue
        linked += 1
        sid2dv[str(s.get('id'))] = d['dv']
        eq = eq_by.get(str(s.get('equipmentsID'))) or s.get('Equipments') or s.get('equipments') or {}
        mc = mc_by.get(str(eq.get('machinesID') or s.get('machinesID'))) or eq.get('Machines') or s.get('Machines') or {}
        d['telemetry'] = canon(s, 'device')
        d['specs'] = {**canon(mc, 'machine'), **canon(eq, 'machine'), **canon(s, 'machine')}
        cfg = {k: _val(s.get(k)) for k in ('model', 'interval', 'range', 'collectionMode', 'scheduleItems', 'measurementPoint', 'axisOrientation') if s.get(k) not in (None, '')}
        if cfg: d['config'] = cfg
        names = {k: v for k, v in dict(sensor=s.get('name') or s.get('sensorName'), equipment=eq.get('name'), machine=mc.get('name')).items() if v}
        for k, v in al_names.get(str(s.get('id')), {}).items(): names.setdefault(k, v)        # ชื่อจาก AlertLogs เป็นตัวสำรอง
        d['apiNames'] = names
        live = canon(s, 'live')                                  # สถานะล่าสุดจาก Vib-Guard: mlStatus (= "Model"), status, vrms, lastSeen
        if live: d['live'] = live
    cap_meta, miss = {}, 0
    for r in caps:
        tel = _val(r.get('telemetryData')); fn = tel.get('file_name') if isinstance(tel, dict) else None
        mt = meta_of(fn) if fn else None                                       # SensorLogs.telemetryData.file_name = ชื่อไฟล์ capture -> (อุปกรณ์, เวลา) = key เดียวกับ dashboard
        if not mt: miss += 1; continue
        cap_meta[f"{mt['dv']}|{mt['t']}"] = {k: v for k, v in dict(id=r.get('id'), **canon(r, 'capture'), **canon(r, 'device')).items() if v is not None}
    m['meta'] = dict(devicesLinked=linked, captures=len(cap_meta))
    cut = time.time() - ALERT_KEEP_DAYS * 86400                # alert ล่าสุด (compact) -> manifest ให้เว็บนับ Alarms 24h
    al = []
    for a in alerts:
        t, dv = _epoch(a.get('createdAt')), sid2dv.get(str(a.get('sensorsID')))
        if t is not None and t >= cut and dv:
            al.append(dict(t=a['createdAt'], dv=dv, status=a.get('status'), ack=bool(a.get('acknowledgedAt')), rem=bool(a.get('isReminder'))))
    if alerts: m['alerts'] = sorted(al, key=lambda x: x['t'], reverse=True)[:500]
    named = sum(1 for d in m['devices'] if (d.get('apiNames') or {}).get('machine'))
    print(f'[{co}] ชื่อเครื่องจักรจาก API: {named}/{len(m["devices"])} ตัว' + (f', alert {len(m["alerts"])} รายการใน {ALERT_KEEP_DAYS} วัน' if alerts else '')
          + ('  <- ถ้าเป็น 0: รัน python -m backend.pulling_meta --discover ดูว่าพบ query machines/equipments ไหม' if not named else ''))
    odd = Counter()                                    # sample rate ที่ต่างจาก VG_FS -> ความเร็ว mm/s ของ capture เหล่านั้นจะคลาดเคลื่อน
    for v in cap_meta.values():
        try:
            if v.get('sampleRate') and abs(float(v['sampleRate']) - FS) > 1: odd[v['sampleRate']] += 1
        except (TypeError, ValueError): pass
    if odd: print(f'[{co}] ⚠ sample rate ของบางรายการไม่ใช่ {FS:g} Hz ({dict(odd)}) -> ตั้ง VG_FS ให้ตรง แล้วรัน python -m backend.ingest --full --only {co}')
    os.makedirs(os.path.join(OUT, 'meta'), exist_ok=True)
    dump(dict(updated=time.strftime('%Y-%m-%dT%H:%M:%S'), captures=cap_meta), os.path.join(OUT, 'meta', co + '.json'), ensure_ascii=False, separators=(',', ':'))
    print(f'[{co}] meta: จับคู่อุปกรณ์ {linked}/{len(m["devices"])} ตัว, capture {len(cap_meta)} รายการ' + (f' (log ที่ไม่มี capture file {miss} รายการ)' if miss else ''))

def zip_members(data, label):
    """คืน (ชื่อ, bytes) ของไฟล์ .csv/.csv.gz; zip ซ้อน zip ก็อ่านได้; zip ที่ถูกตัดท้ายจะกู้เท่าที่อ่านได้"""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if n.endswith('/'): continue
                b = z.read(n)
                if n.lower().endswith('.zip'): yield from zip_members(b, n)
                else: yield n, b
        return
    except zipfile.BadZipFile:
        print(f'  ! {label}: zip เสียหาย/ถูกตัดท้าย -> กู้เท่าที่อ่านได้')
    pos = 0
    while True:
        i = data.find(b'PK\x03\x04', pos)
        if i < 0: return
        _, flag, comp, _, _, _, cs, _, nl, el = struct.unpack('<HHHHHIIIHH', data[i+4:i+30])
        name = data[i+30:i+30+nl].decode('utf-8', 'replace'); ds = i+30+nl+el
        if comp == 0 and name.lower().endswith('.gz'):          # stored + gzip: หาจุดจบจาก gzip เอง
            d = zlib.decompressobj(31)
            try:
                raw = d.decompress(data[ds:])
            except Exception: raw = b''
            if d.eof:
                yield name, raw                      # ถอด gzip แล้ว
                pos = len(data) - len(d.unused_data); continue
            print(f'  ! ข้ามไฟล์ที่ไม่สมบูรณ์: {name.split("/")[-1]}'); return
        elif comp == 8 and cs:
            try: yield name, zlib.decompress(data[ds:ds+cs], -15)
            except Exception: pass
        pos = ds + max(cs, 1)

def parse(b):
    if b[:2] == b'\x1f\x8b': b = gzip.decompress(b)
    b = b.strip()
    if b and not (b[:1].isdigit() or b[:1] in b'-+.'): b = b.split(b'\n', 1)[1]   # ข้าม header
    v = np.fromstring(b.replace(b'\n', b',').replace(b'\r', b'').decode().strip(','), sep=',')
    return v[: len(v)//3*3].reshape(-1, 3)

def metrics(a, meta):
    a = a.astype(np.float64); N = len(a)
    w = np.hanning(N); X = np.fft.rfft(a * w[:, None], axis=0); F = np.abs(X) / (w.sum()/2)
    # ความเร็ว RMS (mm/s) ย่าน VBAND: อินทิเกรตความเร่ง (m/s²) ในโดเมนความถี่ v = a/(2πf) แล้วรวมกำลังตาม Parseval
    fq = np.fft.rfftfreq(N, 1 / FS); band = (fq >= VBAND[0]) & (fq <= VBAND[1])
    if band.any():
        P = 2 * np.abs(X[band]) ** 2 / (N * (w ** 2).sum())
        vel = np.sqrt((P / ((2 * np.pi * fq[band]) ** 2)[:, None]).sum(0)) * 1000
    else: vel = np.zeros(a.shape[1])
    S = F[1:1+NB*GRP]
    p = S.reshape(NB, GRP, 3).max(1) if len(S) >= NB*GRP else np.zeros((NB, 3))
    L = F[1:1+LO_NB*LO_G]
    lo = L.reshape(LO_NB, LO_G, 3).max(1) if len(L) >= LO_NB*LO_G else None
    m = a.mean(0); v = ((a-m)**2).mean(0)
    kurt = ((a-m)**4).mean(0) / np.where(v > 0, v*v, np.nan)
    return dict(u='captures', s=meta['s'], dv=meta['dv'], t=meta['t'], n=N,
                rms=[round(float(x), 3) for x in np.sqrt((a**2).mean(0))],
                vel=[round(float(x), 3) for x in vel],
                peak=[round(float(x), 2) for x in np.abs(a).max(0)],
                kurt=[round(float(x), 2) if x == x else 0 for x in kurt],
                p=[[g3(x) for x in p[:, k]] for k in range(3)],
                lo=None if lo is None else [[g3(x) for x in lo[:, k]] for k in range(3)])

def meta_of(name):
    m = NAME.search(os.path.basename(name))
    if not m: return None
    d, hh, mm, ss, dv = m.groups()[:5]
    return dict(t=f'{d}T{hh}:{mm}:{ss}', dv=dv, s=dv.split('-')[-1])

def files_of(co_dir):
    for dp, dirs, fs in os.walk(co_dir):
        dirs[:] = [d for d in dirs if not d.startswith(JUNK_DIRS)]
        for f in sorted(fs):
            if f.lower().endswith(('.zip', '.csv.gz', '.csv')): yield os.path.join(dp, f)

def other_files(co_dir):
    """ไฟล์ที่ ingest อ่านไม่ได้เพราะนามสกุลไม่รองรับ (ไม่นับ README/.gitkeep/manifest)"""
    ok = ('.zip', '.csv.gz', '.csv', '.txt', '.md', '.gitkeep')
    for dp, dirs, fs in os.walk(co_dir):
        dirs[:] = [d for d in dirs if not d.startswith(JUNK_DIRS)]
        for f in fs:
            if not f.lower().endswith(ok): yield os.path.join(dp, f)

def run(full=False, only=None):
    """full = ประมวลผลใหม่ทั้งหมด ; only = จำกัดเฉพาะบริษัทนี้ (บริษัทอื่นใช้ข้อมูลเดิม ไม่อ่าน raw ใหม่)"""
    os.makedirs(OUT, exist_ok=True); os.makedirs(RAW, exist_ok=True)
    state_p = os.path.join(STATE, '.ingest_state.json')
    state = {} if (full and only is None) or not os.path.exists(state_p) else json.load(open(state_p))
    manifest = []
    cos = {x for x in os.listdir(RAW) if os.path.isdir(os.path.join(RAW, x)) and not x.startswith(('.',) + JUNK_DIRS)}
    cos |= {x[:-5] for x in os.listdir(OUT) if x.endswith('.json') and not x.startswith(('manifest', '_'))}   # บริษัทที่เคยประมวลผลแล้วแม้ลบ raw ออก
    for co in sorted(cos):
        out_p = os.path.join(OUT, co + '.json'); co_dir = os.path.join(RAW, co)
        scan = only is None or co == only            # อ่าน raw ของบริษัทนี้หรือไม่
        redo = full and scan
        if redo: state = {k: v for k, v in state.items() if not k.startswith(co + os.sep)}
        recs = {}; los = {}; lo_p = os.path.join(OUT, 'lo', co + '.json')
        if os.path.exists(out_p) and not redo:
            for r in json.load(open(out_p)): recs[(r['dv'], r['t'])] = r
            try:
                d0 = json.load(open(lo_p, encoding='utf-8'))
                if d0.get('g') == LO_G and d0.get('nb') == LO_NB: los = {k: json.dumps(v, separators=(',', ':')) for k, v in d0['items'].items()}
            except Exception: pass
        new = 0; skipped = []; errs = Counter()
        for fp in (files_of(co_dir) if scan and os.path.isdir(co_dir) else []):
            sig = f'{os.path.getsize(fp)}:{int(os.path.getmtime(fp))}'; key = os.path.relpath(fp, RAW)
            if state.get(key) == sig and os.path.exists(out_p): continue
            print(f'[{co}] อ่าน {os.path.relpath(fp, co_dir)}')
            if fp.lower().endswith('.zip'): it = zip_members(open(fp, 'rb').read(), fp)
            else: it = [(fp, open(fp, 'rb').read())]
            bad = 0
            for name, b in it:
                mt = meta_of(name)
                if not mt:
                    if os.path.basename(name).lower() != 'manifest.csv': skipped.append(name)
                    continue
                if (mt['dv'], mt['t']) in recs: continue
                try:
                    r = metrics(parse(b), mt); lo = r.pop('lo', None); recs[(mt['dv'], mt['t'])] = r; new += 1
                    if lo is not None: los[f"{mt['dv']}|{mt['t']}"] = json.dumps(lo, separators=(',', ':'))
                except Exception as e:
                    bad += 1; errs[f'{type(e).__name__}: {e}'[:140]] += 1
                    if sum(errs.values()) <= 3: print(f'  ! ข้าม {os.path.basename(name)}: {type(e).__name__}: {e}')
            if not bad: state[key] = sig             # ไฟล์ที่พลาดจะไม่ถูกจดว่าเสร็จ รอบหน้าลองใหม่
        if scan and os.path.isdir(co_dir): skipped += [os.path.relpath(x, co_dir) for x in other_files(co_dir)]
        if skipped:
            print(f'[{co}] ⚠ ข้าม {len(skipped)} ไฟล์ที่ไม่รู้จักรูปแบบ (ชื่อไม่ตรง YYYY-MM-DDTHH-MM-SS_<อุปกรณ์>.csv[.gz] หรือนามสกุลไม่รองรับ) ตัวอย่าง:')
            for x in skipped[:3]: print('     ', x)
            print(f'     -> รัน: python -m tools.diagnostics.diagnose {co}  แล้วส่งผลให้ผู้พัฒนาดู')
        if errs:
            print(f'[{co}] ⚠ อ่านไม่สำเร็จ {sum(errs.values())} capture สาเหตุ:')
            for msg, n in errs.most_common(3): print(f'     {n} x {msg}')
        rows = sorted(recs.values(), key=lambda r: (r['t'], r['s']))
        dump(rows, out_p, separators=(',', ':'))
        if los and (new or redo):
            keep = {f"{r['dv']}|{r['t']}" for r in rows}
            dump_lo(lo_p, {k: v for k, v in los.items() if k in keep})
        manifest.append(dict(name=co, count=len(rows), sensors=sorted({r['s'] for r in rows}),
                             devices=[dict(dv=d, count=n) for d, n in sorted(Counter(r['dv'] for r in rows).items())],
                             first=rows[0]['t'] if rows else None, last=rows[-1]['t'] if rows else None))
        print(f'[{co}] รวม {len(rows)} captures (เพิ่มใหม่ {new})')
    for m in manifest: attach_meta(m)
    apply_sensor_labels(manifest)
    dump(dict(updated=time.strftime('%Y-%m-%dT%H:%M:%S'), companies=manifest), os.path.join(OUT, 'manifest.json'), ensure_ascii=False)
    os.makedirs(STATE, exist_ok=True); dump(state, state_p)
    return manifest

if __name__ == '__main__':
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    run('--full' in sys.argv, only)