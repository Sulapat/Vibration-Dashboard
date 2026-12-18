"""เทรน/เทรนใหม่ตัวแยกชนิดความเสียหายจาก label ของผู้เชี่ยวชาญ (เรียกซ้ำได้ทุกครั้งที่มี label ใหม่)
  - คลาสมาจาก label โดยตรง: ผู้เชี่ยวชาญพิมพ์ชนิดใหม่ -> เทรนครั้งถัดไปมีคลาสนั้นเอง (เมื่อมีตัวอย่างพอ MIN_PER_CLASS)
  - ประเมินด้วย GroupKFold (แบ่งตามช่วง label/เซนเซอร์-วัน ไม่ให้ capture ติดกันรั่วข้าม fold) -> macro-F1 จริง ไม่ใช่ตัวเลขสวยจากข้อมูลซ้ำ
  - โมเดลใหม่ถูกบันทึกเสมอ แต่จะ "นำไปใช้จริง" (promote) เมื่อผ่านเกณฑ์ ; ป้าย experimental จนกว่าจะมีข้อมูลพอและ F1 ถึงเกณฑ์
ใช้:  python -m ml.train_supervised [--no-promote]"""
import argparse
import joblib, numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from ml import collect, config, features as F, registry


def _pipe(seed=0):
    return Pipeline([('imp', SimpleImputer(strategy='median', keep_empty_features=True)), ('sc', StandardScaler()),
                     ('rf', RandomForestClassifier(n_estimators=400, class_weight='balanced_subsample', random_state=seed, n_jobs=-1))])


def evaluate(X, y, w, groups, seed=0, stratified=False):
    """GroupKFold CV -> metrics dict | None (ถ้ากลุ่มน้อยเกินไปจะประเมินไม่ได้)
    stratified=True: StratifiedGroupKFold (รักษาสัดส่วนคลาสในแต่ละ fold + กำหนด seed ให้ผลซ้ำได้) -- ใช้กับ role 'fault' ที่บางคลาสมี episode น้อย
    GroupKFold ธรรมดาอาจจับทุก episode ของคลาสหายากไปอยู่ fold เดียวกัน ทำให้ fold นั้นไม่เหลือตัวอย่างคลาสนั้นให้เรียนเลย"""
    n_groups = len(set(groups.tolist()))
    if n_groups < 3:
        return None
    pred = np.empty(len(y), dtype=object)
    cv = StratifiedGroupKFold(n_splits=min(5, n_groups), shuffle=True, random_state=seed) if stratified else GroupKFold(n_splits=min(5, n_groups))
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')                  # เตือนว่าบางคลาสมีน้อยกว่าจำนวน fold -- รายงานเองใน perClass.support แล้ว
        splits = list(cv.split(X, y, groups))
    for tr, te in splits:
        p = _pipe(seed); p.fit(X[tr], y[tr], rf__sample_weight=w[tr]); pred[te] = p.predict(X[te])
    classes = sorted(set(y.tolist()))
    pr, rc, f1, sup = precision_recall_fscore_support(y, pred, labels=classes, zero_division=0)
    return {'accuracy': round(float(accuracy_score(y, pred)), 4), 'macroF1': round(float(f1_score(y, pred, average='macro', labels=classes, zero_division=0)), 4),
            'perClass': {c: {'precision': round(float(a), 3), 'recall': round(float(b), 3), 'f1': round(float(c_), 3), 'support': int(s)} for c, a, b, c_, s in zip(classes, pr, rc, f1, sup)},
            'confusion': {'labels': classes, 'matrix': confusion_matrix(y, pred, labels=classes).tolist()}, 'folds': min(5, n_groups)}


def train(scope='global', companies=None, promote=True, log=print):
    """-> manifest | None (None = ข้อมูล label ยังไม่พอ)"""
    cos = companies or collect.companies()
    d = collect.labeled(cos, kind=config.classifier_label_kind())     # แยก label ระดับความรุนแรง ออกจากชนิดความเสียหาย (ดู config.SPLIT_LABELS)
    n = len(d['y'])
    if n < config.MIN_TOTAL:
        log(f'[supervised:{scope}] label ยังน้อย ({n} < {config.MIN_TOTAL} captures) -- ข้าม'); return None
    counts = {c: int((d['y'] == c).sum()) for c in sorted(set(d['y'].tolist()))}
    skipped = {c: k for c, k in counts.items() if k < config.MIN_PER_CLASS}
    keep = np.array([counts[c] >= config.MIN_PER_CLASS for c in d['y']])
    if len(counts) - len(skipped) < 2:
        log(f'[supervised:{scope}] ต้องมีอย่างน้อย 2 คลาสที่มี >= {config.MIN_PER_CLASS} captures (ตอนนี้ {counts}) -- ข้าม'); return None
    X, y, w, g = d['X'][keep], d['y'][keep], d['w'][keep], d['groups'][keep]
    kept = {'co': [c for c, k in zip(d['co'], keep) if k], 'keys': [c for c, k in zip(d['keys'], keep) if k], 'y': y, 'w': w}
    metrics = evaluate(X, y, w, g)
    pipe = _pipe(); pipe.fit(X, y, rf__sample_weight=w)
    mid, md = registry.new_dir('classifier')
    joblib.dump(pipe, md / 'model.joblib')
    f1 = metrics['macroF1'] if metrics else None
    stable = bool(metrics and len(y) >= config.STABLE_MIN_CAPTURES and f1 >= config.STABLE_MIN_F1)
    m = {'id': mid, 'role': 'classifier', 'kind': 'sklearn', 'file': 'model.joblib', 'version': mid, 'scope': scope, 'trainedAt': registry.now(),
         'feature_version': F.FEATURE_VERSION, 'features': F.FEATURES, 'classes': [str(c) for c in pipe.classes_], 'abstain_p': config.ABSTAIN_P,
         'experimental': not stable, 'nLabels': int(len(y)), 'nEpisodes': len(set(g.tolist())), 'classCounts': {c: k for c, k in counts.items() if c not in skipped},
         'skippedClasses': skipped, 'datasetHash': collect.dataset_hash(kept),
         'metrics': metrics}
    if skipped:
        log(f'[supervised:{scope}] คลาสที่ยังไม่ถูกนำไปเทรน (ตัวอย่างน้อยกว่า {config.MIN_PER_CLASS}): {skipped}')
    cur = registry.active()['classifier'].get(scope)
    prev = None
    if cur:
        try: prev = (registry.manifest(cur).get('metrics') or {}).get('macroF1')
        except (OSError, ValueError): prev = None
    # หลักการ: label สะสมต่อเนื่อง โมเดลใหม่เรียนจาก label ทั้งหมด (รวมที่ผู้เชี่ยวชาญเพิ่งแก้) จึงนำไปใช้ถ้าคุณภาพพื้นฐานผ่านเกณฑ์
    # ไม่เทียบ F1 กับตัวเก่าเป็นเกณฑ์ตัดสิน (ชุดข้อมูล/จำนวนคลาสต่างกัน เทียบกันตรง ๆ ไม่ได้ และจะทำให้โมเดลไม่เคยเรียนคลาสยาก ๆ)
    # แต่ถ้า F1 ตกจากเดิมเกิน PROMOTE_TOLERANCE จะติดธง regression ให้ dashboard เตือน (มักแปลว่า label ขัดแย้งกัน) ; ย้อนกลับได้ด้วย `python -m ml.registry promote <id>`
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
        registry.promote('classifier', scope, mid)
    log(f'[supervised:{scope}] {n} captures · {len(counts) - len(skipped)} คลาส · CV macro-F1 = {f1}' + (f' (เดิม {prev})' if prev is not None else '') + f' -> {mid}'
        + (' [นำไปใช้งานแล้ว]' if ok else f' [ยังไม่นำไปใช้: {why or "--no-promote"}]') + (' ⚠ F1 ตกจากเดิม: ตรวจว่า label ขัดแย้งกันหรือไม่' if m['regression'] else ''))
    m['promoted'] = bool(ok)
    return m


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--no-promote', action='store_true'); ap.add_argument('--company', action='append')
    a = ap.parse_args()
    train('global', a.company, promote=not a.no_promote)
