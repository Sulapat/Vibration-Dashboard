"""ทำนายทุก capture ด้วยโมเดลที่ใช้งานอยู่ แล้วเขียน data/pred/<บริษัท>.json ให้ dashboard อ่าน (โครงสร้างตรงกับ src/utils/diagnosis.js)
  {"generated": ..., "classifier": {id,version,trainedAt,classes,experimental,nLabels,metrics{macroF1,accuracy}} | null,
   "anomaly": {id,version,trainedAt,threshold,nTrain,clusters} | null, "pending": จำนวน label ที่ใส่หลังเทรนล่าสุด,
   "captures": {"dv|t": {"label","p","top":[[คลาส,p]...],"uncertain", "score","flag","cluster","dev"}}}
ใช้:  python -m ml.predict [--company MWA]"""
import argparse, json, os
import numpy as np
from ml import adapters, collect, config, labels_store, registry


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
        caps = {k: {} for k in feat['keys']}
        for role, m in (('classifier', clf_m), ('anomaly', an_m)):
            if not m or not len(feat['keys']):
                continue
            try:
                ad = adapters.load(m)
                if getattr(ad, 'needs_records', False):                 # โมเดล window-based ต้องใช้สเปกตรัมดิบ + เวลา ไม่ใช่แค่ฟีเจอร์
                    res = ad.predict(feat['X'], np.array(feat['dv']), records=recs, ts=feat['t'])
                else:
                    res = ad.predict(feat['X'], np.array(feat['dv']))
            except Exception as e:                                   # โมเดลเสีย/ฟีเจอร์ไม่ตรง: ข้ามตัวนี้ ไม่ให้ทั้งรอบล่ม
                log(f'[predict:{co}] โมเดล {m["id"]} ใช้ไม่ได้: {e}'); continue
            for k, r in zip(feat['keys'], res):
                caps[k].update(r)
        trained = (clf_m or {}).get('trainedAt', '')
        pending = sum(1 for i in labels_store.read(co) if i['at'] > trained)
        doc = {'generated': registry.now(),
               'classifier': _summary(clf_m, ('id', 'version', 'trainedAt', 'classes', 'experimental', 'nLabels', 'scope', 'regression', 'prevMacroF1')),
               'anomaly': _summary(an_m, ('id', 'version', 'trainedAt', 'threshold', 'nTrain', 'clusters', 'scope')),
               'pending': pending, 'captures': {k: v for k, v in caps.items() if v}}
        config.PRED_DIR.mkdir(parents=True, exist_ok=True)
        p = config.PRED_DIR / f'{co}.json'
        tmp = p.with_name(p.name + f'.{os.getpid()}.tmp')
        tmp.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        os.replace(tmp, p)
        log(f'[predict:{co}] {len(doc["captures"])}/{len(recs)} captures · classifier={clf_m and clf_m["id"]} · anomaly={an_m and an_m["id"]} -> {p.name}')
        out.append(co)
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--company', action='append')
    run(ap.parse_args().company)
