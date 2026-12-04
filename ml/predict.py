"""ทำนายทุก capture ด้วยโมเดลที่ใช้งานอยู่ แล้วเขียน data/pred/<บริษัท>.json ให้ dashboard อ่าน (โครงสร้างตรงกับ src/utils/diagnosis.js)
  {"generated": ..., "classifier": {id,version,trainedAt,classes,experimental,nLabels,metrics{macroF1,accuracy}} | null,
   "fault": {id,version,trainedAt,classes,experimental,nLabels,metrics{macroF1,accuracy},topFeatures} | null  (ตัวแยกชนิดความเสียหาย),
   "anomaly": {id,version,trainedAt,threshold,nTrain,clusters} | null, "pending": จำนวน label ที่ใส่หลังเทรนล่าสุด, "faultPending": เช่นเดียวกันของ label ชนิดความเสียหาย,
   "captures": {"dv|t": {"label","p","top":[[คลาส,p]...],"uncertain", "score","flag","cluster","dev", "fault": {"label","p","top","uncertain"}}}}
ใช้:  python -m ml.predict [--company MWA]"""
import argparse, json, os
import numpy as np
from ml import adapters, collect, config, labels_store, registry
from ml.classes import kind_of


def _summary(m, keys):
    if not m:
        return None
    s = {k: m[k] for k in keys if k in m}
    if m.get('metrics'):
        s['metrics'] = {k: m['metrics'][k] for k in ('macroF1', 'accuracy') if k in m['metrics']}
    return s


def run(companies=None, log=print):
    out = []
    for co in companies or collect.companies():
        recs = collect.records(co)
        feat = collect.features(co, recs)
        clf_m, an_m = registry.active_for('classifier', co), registry.active_for('anomaly', co)
        fault_m = registry.active_for('fault', co) if config.FAULT_ENABLED else None
        caps = {k: {} for k in feat['keys']}
        ff_X = None
        for role, m in (('classifier', clf_m), ('anomaly', an_m), ('fault', fault_m)):
            if not m or not len(feat['keys']):
                continue
            try:
                X = feat['X']
                if role == 'fault':                                      # ตัวแยกชนิดความเสียหายรับฟีเจอร์ทั่วไป + ฟีเจอร์ความเสียหาย (คำนวณเมื่อมีโมเดลเท่านั้น)
                    if ff_X is None:
                        ff_X = collect.fault_features(co, recs, feat)
                    X = np.hstack([feat['X'], ff_X])
                ad = adapters.load(m)
                if getattr(ad, 'needs_records', False):                 # โมเดล window-based ต้องใช้สเปกตรัมดิบ + เวลา ไม่ใช่แค่ฟีเจอร์
                    res = ad.predict(X, np.array(feat['dv']), records=recs, ts=feat['t'])
                else:
                    res = ad.predict(X, np.array(feat['dv']))
            except Exception as e:                                   # โมเดลเสีย/ฟีเจอร์ไม่ตรง: ข้ามตัวนี้ ไม่ให้ทั้งรอบล่ม
                log(f'[predict:{co}] โมเดล {m["id"]} ใช้ไม่ได้: {e}'); continue
            for k, r in zip(feat['keys'], res):
                if role == 'fault':
                    if r: caps[k]['fault'] = r                           # แยกคีย์ 'fault' ไม่ปนกับ label/p/top ของ classifier
                else:
                    caps[k].update(r)
        split = config.classifier_label_kind() is not None
        labs = labels_store.read(co)
        pending = sum(1 for i in labs if i['at'] > (clf_m or {}).get('trainedAt', '') and not (split and kind_of(i['cls']) == 'fault'))
        fault_pending = sum(1 for i in labs if i['at'] > (fault_m or {}).get('trainedAt', '') and kind_of(i['cls']) == 'fault')
        doc = {'generated': registry.now(),
               'classifier': _summary(clf_m, ('id', 'version', 'trainedAt', 'classes', 'experimental', 'nLabels', 'scope', 'regression', 'prevMacroF1')),
               'fault': _summary(fault_m, ('id', 'version', 'trainedAt', 'classes', 'experimental', 'nLabels', 'scope', 'regression', 'prevMacroF1', 'topFeatures')),
               'anomaly': _summary(an_m, ('id', 'version', 'trainedAt', 'threshold', 'nTrain', 'clusters', 'scope')),
               'pending': pending, 'faultPending': fault_pending, 'captures': {k: v for k, v in caps.items() if v}}
        config.PRED_DIR.mkdir(parents=True, exist_ok=True)
        p = config.PRED_DIR / f'{co}.json'
        tmp = p.with_name(p.name + f'.{os.getpid()}.tmp')
        tmp.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        os.replace(tmp, p)
        log(f'[predict:{co}] {len(doc["captures"])}/{len(recs)} captures · classifier={clf_m and clf_m["id"]} · fault={fault_m and fault_m["id"]} · anomaly={an_m and an_m["id"]} -> {p.name}')
        out.append(co)
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--company', action='append')
    run(ap.parse_args().company)
