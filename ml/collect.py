"""เก็บข้อมูลเพื่อเทรน: data/<บริษัท>.json (+ meta + manifest) -> ตารางฟีเจอร์ (แคช) -> ชุดข้อมูลที่มี label
  features(co)   ฟีเจอร์ของทุก capture (คำนวณเฉพาะ capture ใหม่ ที่เหลือใช้แคช data/ml/features/<co>.npz)
  fault_features(co)  ฟีเจอร์ชนิดความเสียหาย (ml/fault_features.py) ของทุก capture (แคช data/ml/features/<co>.fault.npz)
  labeled(cos, kind)  capture ที่ผู้เชี่ยวชาญ label แล้ว (ขยายจากช่วงเวลา -> ทีละ capture) พร้อมน้ำหนัก/กลุ่มสำหรับ cross-validation
รัน `python -m ml.collect` เพื่อดูสรุปจำนวนข้อมูล/label และส่งออกชุดข้อมูล CSV (--export)"""
import csv, gzip, hashlib, json, sys
import numpy as np
from ml import config, features as F, labels_store
from ml import fault_features as FF
from ml.classes import canonical, kind_of

key_of = lambda r: f"{r['dv']}|{r['t']}"


def _json(p, default):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def companies():
    m = _json(config.DATA / 'manifest.json', {})
    names = [c['name'] for c in m.get('companies', []) if isinstance(c, dict) and c.get('name')]
    if not names:
        names = [p.stem for p in sorted(config.DATA.glob('*.json')) if not p.stem.startswith('_') and p.stem != 'manifest']
    return names


def records(co):
    r = _json(config.DATA / f'{co}.json', [])
    return [x for x in r if isinstance(x, dict) and x.get('dv') and x.get('t')] if isinstance(r, list) else []


def _specs(co):
    m = _json(config.DATA / 'manifest.json', {})
    for c in m.get('companies', []):
        if c.get('name') == co:
            return {d['dv']: (d.get('specs') or {}) for d in c.get('devices', []) if isinstance(d, dict) and d.get('dv')}
    return {}


def _rpm(specs, dv):
    try:
        v = float((specs.get(dv) or {}).get('runningSpeed'))
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def features(co, recs=None):
    """-> dict(keys, dv, t, X, fs, rpm) เรียงตามลำดับใน data/<co>.json"""
    recs = records(co) if recs is None else recs
    meta = (_json(config.DATA / 'meta' / f'{co}.json', {}).get('captures') or {})
    specs = _specs(co)
    cache_p = config.FEAT_DIR / f'{co}.npz'
    old = {}
    try:
        z = np.load(cache_p, allow_pickle=False)
        if int(z['ver']) == F.FEATURE_VERSION and z['X'].shape[1] == len(F.FEATURES):
            old = {k: (x, a, b) for k, x, a, b in zip(z['keys'].tolist(), z['X'], z['fs'], z['rpm'])}
    except (OSError, ValueError, KeyError):
        pass
    n = len(recs); X = np.empty((n, len(F.FEATURES))); FS = np.empty(n); RPM = np.empty(n); fresh = 0
    for i, r in enumerate(recs):
        k = key_of(r)
        fs = (meta.get(k) or {}).get('sampleRate')
        fs = float(fs) if isinstance(fs, (int, float)) and fs > 0 else float(config.DEFAULT_FS)
        rpm = _rpm(specs, r['dv']); rpm_v = rpm if rpm else np.nan
        hit = old.get(k)
        if hit is not None and hit[1] == fs and (hit[2] == rpm_v or (np.isnan(hit[2]) and np.isnan(rpm_v))):
            X[i] = hit[0]
        else:
            X[i] = F.extract(r, fs, rpm); fresh += 1
        FS[i], RPM[i] = fs, rpm_v
    if fresh or len(old) != n:
        config.FEAT_DIR.mkdir(parents=True, exist_ok=True)
        tmp = cache_p.with_name(cache_p.name + '.tmp.npz')
        np.savez_compressed(tmp, keys=np.array([key_of(r) for r in recs], dtype=str), X=X, fs=FS, rpm=RPM, ver=F.FEATURE_VERSION)
        tmp.replace(cache_p)
    return {'keys': [key_of(r) for r in recs], 'dv': [r['dv'] for r in recs], 't': [r['t'] for r in recs], 'X': X, 'fs': FS, 'rpm': RPM}


def fault_features(co, recs=None, feat=None):
    """ฟีเจอร์ชนิดความเสียหายของทุก capture -> ndarray (n, len(FF.FEATURES)) เรียงตาม recs ; แคชแยกไฟล์ ตรวจด้วย sig (RPM/ตลับลูกปืน/sample rate/ความถี่ไฟฟ้า)
    คำนวณใหม่เฉพาะ capture ใหม่หรือที่ spec เปลี่ยน"""
    recs = records(co) if recs is None else recs
    feat = feat or features(co, recs)
    specs, ctxs = _specs(co), {}
    cache_p = config.FEAT_DIR / f'{co}.fault.npz'
    old = {}
    try:
        z = np.load(cache_p, allow_pickle=False)
        if int(z['ver']) == config.FAULT_FEATURE_VERSION and z['X'].shape[1] == len(FF.FEATURES):
            old = {k: (x, s) for k, x, s in zip(z['keys'].tolist(), z['X'], z['sig'].tolist())}
    except (OSError, ValueError, KeyError):
        pass
    n = len(recs); X = np.empty((n, len(FF.FEATURES))); sigs = []; fresh = 0
    for i, r in enumerate(recs):
        dv = r['dv']
        if dv not in ctxs:
            ctxs[dv] = FF.context(specs.get(dv), _rpm(specs, dv))
        c = ctxs[dv]; fs = float(feat['fs'][i]); k = feat['keys'][i]
        sig = f"{fs}|{c['sig']}"; sigs.append(sig)
        hit = old.get(k)
        if hit is not None and hit[1] == sig:
            X[i] = hit[0]
        else:
            X[i] = FF.extract(r, fs, c); fresh += 1
    if fresh or len(old) != n:
        config.FEAT_DIR.mkdir(parents=True, exist_ok=True)
        tmp = cache_p.with_name(cache_p.name + '.tmp.npz')
        np.savez_compressed(tmp, keys=np.array(feat['keys'], dtype=str), X=X, sig=np.array(sigs, dtype=str), ver=config.FAULT_FEATURE_VERSION)
        tmp.replace(cache_p)
    return X


def labeled(cos, kind=None):
    """capture ที่มี label ของบริษัทใน cos -> dict(X, y, w, groups, keys, co, dv, t, label_id, evidence, skipped)
    kind: None = ทุก label | 'severity' = ระดับความรุนแรง (+Normal) | 'fault' = ชนิดความเสียหาย (+Normal) -- กรองก่อนเลือก "ล่าสุดชนะ"
    เพื่อให้ label สองประเภทของ capture เดียวกันไม่ทับกัน ; ช่วงเวลาที่ซ้อนกัน: label ที่แก้ล่าสุดชนะ ; groups ใช้แบ่ง fold ตอน CV (ช่วงเดียวกัน/เซนเซอร์เดียวกันวันเดียวกันอยู่ fold เดียวกัน ไม่รั่วข้าม fold)"""
    rows = []
    for co in cos:
        recs = records(co)
        if not recs:
            continue
        feat = features(co, recs)
        by_dv = {}
        for i, dv in enumerate(feat['dv']):
            by_dv.setdefault(dv, []).append(i)
        pick = {}
        for lb in sorted(labels_store.read(co), key=lambda x: x['at']):
            if kind and kind_of(lb['cls']) not in (kind, 'normal'):
                continue
            for i in by_dv.get(lb['dv'], []):
                if lb['from'] <= feat['t'][i] <= lb['to']:
                    pick[i] = lb
        for i, lb in pick.items():
            day = feat['t'][i][:10]
            rows.append((co, i, feat, lb, lb['id'] if lb['from'] != lb['to'] else f"{co}|{lb['dv']}|{day}"))
    out = {k: [] for k in ('keys', 'co', 'dv', 't', 'y', 'w', 'groups', 'label_id', 'evidence')}
    X = []
    for co, i, feat, lb, g in rows:
        out['keys'].append(feat['keys'][i]); out['co'].append(co); out['dv'].append(feat['dv'][i]); out['t'].append(feat['t'][i])
        out['y'].append(canonical(lb['cls'])); out['w'].append(config.CONFIRMED_WEIGHT if lb['evidence'] == 'confirmed' else 1.0)
        out['groups'].append(g); out['label_id'].append(lb['id']); out['evidence'].append(lb['evidence']); X.append(feat['X'][i])
    out['X'] = np.array(X) if X else np.empty((0, len(F.FEATURES)))
    for k in ('y', 'w', 'groups'):
        out[k] = np.array(out[k])
    return out


def dataset_hash(d):
    h = hashlib.sha1()
    for c, k, y, w in sorted(zip(d['co'], d['keys'], d['y'].tolist(), d['w'].tolist())):
        h.update(f'{c}|{k}|{y}|{w}\n'.encode())
    return h.hexdigest()[:12]


def export_csv(path, cos):
    """ส่งออกชุดข้อมูลที่ label แล้วเป็น CSV(.gz) สำหรับเอาไปเทรน/วิเคราะห์ข้างนอก"""
    d = labeled(cos)
    op = gzip.open if str(path).endswith('.gz') else open
    with op(path, 'wt', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['company', 'key', 'dv', 't', 'label', 'evidence', 'weight', 'label_id'] + F.FEATURES)
        for i in range(len(d['keys'])):
            w.writerow([d['co'][i], d['keys'][i], d['dv'][i], d['t'][i], d['y'][i], d['evidence'][i], d['w'][i], d['label_id'][i]] + [('' if np.isnan(v) else round(float(v), 6)) for v in d['X'][i]])
    return len(d['keys'])


if __name__ == '__main__':
    cos = companies()
    print(f'DATA = {config.DATA}')
    for co in cos:
        n = len(records(co)); lb = labels_store.read(co); d = labeled([co])
        cls = {}
        for y in d['y']: cls[y] = cls.get(y, 0) + 1
        print(f'{co}: {n} captures · {len(lb)} label · {len(d["keys"])} capture ที่ label แล้ว {cls}')
    if '--export' in sys.argv:
        out = sys.argv[sys.argv.index('--export') + 1] if len(sys.argv) > sys.argv.index('--export') + 1 else 'labeled_dataset.csv.gz'
        print('ส่งออก', export_csv(out, cos), 'แถว ->', out)
