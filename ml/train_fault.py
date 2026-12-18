"""เทรน/เทรนใหม่ "ตัวแยกชนิดความเสียหาย" (role 'fault') -- Unbalance / Misalignment / Bearing - Inner race / ... จาก label ผู้เชี่ยวชาญ
  ข้อมูล   : label ที่เป็น "ชนิดความเสียหาย" + Normal เท่านั้น (ml/classes.kind_of) ; label ระดับความรุนแรง (SATISFACTORY/UNACCEPTABLE ...) ไม่ถูกนำมาเทรนตัวนี้
  ฟีเจอร์  : features.py (ภาพรวมสเปกตรัม) + fault_features.py (ความถี่ตลับลูกปืน BPFO/BPFI/BSF/FTF, ฮาร์มอนิก 1X..10X, 0.5X, 2×ไลน์, พื้นสัญญาณย่านสูง, อัตราส่วนข้ามแกน)
             ต้องมี runningSpeed + bearingList ใน specs ของเครื่อง (manifest.json) เพื่อให้ฟีเจอร์ตลับลูกปืน/ฮาร์มอนิกคำนวณได้ ; ไม่มี = NaN โมเดลเติมค่ากลาง
  ประเมิน  : StratifiedGroupKFold ตามช่วง label/เซนเซอร์-วัน (แบ่งตาม episode ไม่รั่วข้าม fold + รักษาสัดส่วนคลาส ; ใช้ evaluate ของ train_supervised)
  ผลลัพธ์  : models/<id>/model.joblib + manifest.json (role 'fault', kind 'sklearn') ; นำไปใช้จริงเมื่อ macro-F1 ผ่าน MIN_F1_TO_PROMOTE ; manifest.topFeatures = ฟีเจอร์ที่โมเดลใช้ตัดสินมากที่สุด
ใช้:  python -m ml.train_fault [--no-promote] [--company MWA]     แล้ว  python -m ml.predict  เพื่ออัปเดต dashboard
ใช้โมเดลที่เทรนข้างนอกแทน: วางไฟล์ + manifest.json (role 'fault') ใน models/<id>/ แล้ว  python -m ml.registry promote <id>   (ดู docstring ของ ml/registry.py และ ml/adapters.py)"""
import argparse
import joblib, numpy as np
from ml import collect, config, features as F, fault_features as FF, registry
from ml.train_supervised import _pipe, evaluate

NAMES = F.FEATURES + FF.FEATURES


def _build(cos):
    d = collect.labeled(cos, kind='fault')
    if not len(d['y']):
        return d, np.empty((0, len(NAMES)))
    pos, fx = {}, {}
    for co in sorted(set(d['co'])):
        recs = collect.records(co); feat = collect.features(co, recs)
        pos[co] = {k: i for i, k in enumerate(feat['keys'])}
        fx[co] = collect.fault_features(co, recs, feat)
    extra = np.array([fx[c][pos[c][k]] for c, k in zip(d['co'], d['keys'])])
    return d, np.hstack([d['X'], extra])


def train(scope='global', companies=None, promote=True, log=print):
    """-> manifest | None (None = label ชนิดความเสียหายยังไม่พอ)"""
    cos = companies or collect.companies()
    d, X_all = _build(cos)
    n = len(d['y'])
    if n < config.MIN_TOTAL:
        log(f'[fault:{scope}] label ชนิดความเสียหายยังน้อย ({n} < {config.MIN_TOTAL} captures) -- ข้าม'); return None
    counts = {c: int((d['y'] == c).sum()) for c in sorted(set(d['y'].tolist()))}
    skipped = {c: k for c, k in counts.items() if k < config.MIN_PER_CLASS}
    keep = np.array([counts[c] >= config.MIN_PER_CLASS for c in d['y']])
    if len(counts) - len(skipped) < 2:
        log(f'[fault:{scope}] ต้องมีอย่างน้อย 2 คลาส (รวม Normal) ที่มี >= {config.MIN_PER_CLASS} captures (ตอนนี้ {counts}) -- ข้าม'); return None
    X, y, w, g = X_all[keep], d['y'][keep], d['w'][keep], d['groups'][keep]
    if not any(c != 'Normal' for c in set(y.tolist())):
        log(f'[fault:{scope}] มีแต่ Normal -- ข้าม'); return None
    kept = {'co': [c for c, k in zip(d['co'], keep) if k], 'keys': [c for c, k in zip(d['keys'], keep) if k], 'y': y, 'w': w}
    metrics = evaluate(X, y, w, g, stratified=True)
    pipe = _pipe(); pipe.fit(X, y, rf__sample_weight=w)
    imp = pipe.named_steps['rf'].feature_importances_
    top = [[NAMES[i], round(float(imp[i]), 4)] for i in np.argsort(imp)[::-1][:10]]
    mid, md = registry.new_dir('fault')
    joblib.dump(pipe, md / 'model.joblib')
    f1 = metrics['macroF1'] if metrics else None
    stable = bool(metrics and len(y) >= config.STABLE_MIN_CAPTURES and f1 >= config.STABLE_MIN_F1)
    m = {'id': mid, 'role': 'fault', 'kind': 'sklearn', 'file': 'model.joblib', 'version': mid, 'scope': scope, 'trainedAt': registry.now(),
         'feature_version': F.FEATURE_VERSION, 'fault_feature_version': config.FAULT_FEATURE_VERSION, 'features': NAMES,
         'classes': [str(c) for c in pipe.classes_], 'abstain_p': config.ABSTAIN_P, 'experimental': not stable, 'nLabels': int(len(y)),
         'nEpisodes': len(set(g.tolist())), 'classCounts': {c: k for c, k in counts.items() if c not in skipped}, 'skippedClasses': skipped,
         'datasetHash': collect.dataset_hash(kept), 'topFeatures': top, 'metrics': metrics}
    if skipped:
        log(f'[fault:{scope}] คลาสที่ยังไม่ถูกนำไปเทรน (ตัวอย่างน้อยกว่า {config.MIN_PER_CLASS}): {skipped}')
    cur = registry.active()['fault'].get(scope)
    prev = None
    if cur:
        try: prev = (registry.manifest(cur).get('metrics') or {}).get('macroF1')
        except (OSError, ValueError): prev = None
    ok, why = promote, ''
    if promote:
        if f1 is None and cur:
            ok, why = False, 'ประเมิน CV ไม่ได้ (กลุ่มน้อยเกินไป) และมีโมเดลใช้งานอยู่แล้ว'
        elif f1 is not None and f1 < config.MIN_F1_TO_PROMOTE:
            ok, why = False, f'macro-F1 {f1} < {config.MIN_F1_TO_PROMOTE}'
    m['prevMacroF1'] = prev
    m['regression'] = bool(f1 is not None and prev is not None and f1 < prev - config.PROMOTE_TOLERANCE)
    registry.write_manifest(md, m)
    if ok:
        registry.promote('fault', scope, mid)
    log(f'[fault:{scope}] {n} captures · {len(counts) - len(skipped)} คลาส · CV macro-F1 = {f1}' + (f' (เดิม {prev})' if prev is not None else '') + f' -> {mid}'
        + (' [นำไปใช้งานแล้ว]' if ok else f' [ยังไม่นำไปใช้: {why or "--no-promote"}]') + (' ⚠ F1 ตกจากเดิม: ตรวจว่า label ขัดแย้งกันหรือไม่' if m['regression'] else ''))
    m['promoted'] = bool(ok)
    return m


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--no-promote', action='store_true'); ap.add_argument('--company', action='append')
    a = ap.parse_args()
    train('global', a.company, promote=not a.no_promote)
