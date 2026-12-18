"""ทดสอบวงจรทั้งเส้น: python ml/tests/test_pipeline.py  (หรือ pytest) -- ใช้โฟลเดอร์ชั่วคราว ไม่แตะข้อมูลจริง"""
import json, os, sys, tempfile
from pathlib import Path
tmp = Path(tempfile.mkdtemp(prefix='vgml_'))
os.environ.update(VG_ROOT=str(tmp), VG_DATA=str(tmp / 'data'), VG_MODELS=str(tmp / 'models'), VG_CLASSIFIER_SCOPE='global', VG_ANOMALY_SCOPE='company', VG_SPLIT_LABELS='0', VG_FAULT_MODEL='0')   # โหมดเดิม: classifier เรียนทุก label (ชนิดใหม่ทดสอบใน test_fault.py)
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
from ml import adapters, collect, config, demo_data, label_api, labels_store, registry, retrain, features as F

def test_all():
    truth = demo_data.make('DEMO')
    keys = list(truth)
    quiet = lambda *a: None
    # 1) ยังไม่มี label: ได้ unsupervised + ทำนาย แต่ไม่มี classifier
    r = retrain.run(log=quiet)
    assert 'unsupervised' in r['did'] and 'predict' in r['did'], r
    pred = json.loads((config.PRED_DIR / 'DEMO.json').read_text())
    assert pred['classifier'] is None and pred['anomaly']['clusters'] >= 2
    a = pred['captures']
    assert 0 <= min(v['score'] for v in a.values()) and max(v['score'] for v in a.values()) <= 1
    flagged = [k for k, v in a.items() if v['flag']]
    assert flagged, 'ต้องมี capture ที่ถูกธงอย่างน้อยบางตัว'
    # 2) รอบที่สองไม่มีอะไรเปลี่ยน -> ไม่เทรนซ้ำ
    assert retrain.run(log=quiet)['did'] == []
    # 3) ผู้เชี่ยวชาญใส่ label ผ่าน label_api (ช่วงเวลา + capture เดี่ยว) -> เทรน classifier
    user = {'name': 'expert1', 'company': 'DEMO', 'platform': False, 'can_label': True}
    by = {}
    for k, f in truth.items(): by.setdefault((k.split('|')[0], f), []).append(k.split('|')[1])
    for (dv, f), ts in by.items():
        ts.sort(); st, body = label_api.handle('POST', ['labels', 'DEMO'], {'dv': dv, 'from': ts[0], 'to': ts[-1], 'cls': f.lower() if f == 'Normal' else f, 'evidence': 'confirmed' if f != 'Normal' else 'signal'}, user)
        assert st == 200, body
    r = retrain.run(log=quiet)
    assert 'supervised:global' in r['did'], r
    pred = json.loads((config.PRED_DIR / 'DEMO.json').read_text())
    m = pred['classifier']
    assert m and set(m['classes']) == set(demo_data.FAULTS), m['classes']
    assert m['metrics']['macroF1'] > .85, m['metrics']
    right = sum(pred['captures'][k]['label'] == truth[k] for k in keys) / len(keys)
    assert right > .9, right
    assert pred['pending'] == 0
    # 4) label ที่ขัดแย้งกับสัญญาณ (ตัดช่วง Unbalance ไปเรียก Looseness ทั้งที่สัญญาณเหมือนกัน) -> F1 ตก ต้องติดธง regression ; ลบแล้วกลับมาดี
    dv = 'DV-A'; ts = sorted(k.split('|')[1] for k in keys if k.startswith(dv + '|') and truth[k] == 'Unbalance')
    st, body = label_api.handle('POST', ['labels', 'DEMO'], {'dv': dv, 'from': ts[0], 'to': ts[-1], 'cls': ' looseness ', 'saw': {'label': 'Unbalance', 'p': .9, 'model': m['id']}}, user)
    assert st == 200 and body['item']['cls'] == 'Looseness' and body['item']['saw']['label'] == 'Unbalance'
    lid = body['item']['id']
    assert 'supervised:global' in retrain.run(log=quiet)['did']
    bad = json.loads((config.PRED_DIR / 'DEMO.json').read_text())['classifier']
    assert bad['regression'] is True and bad['id'] != m['id'], bad
    # 5) ลบ label -> ประวัติยังอยู่ใน log ; label ถูกถอดจากชุดเทรน ; F1 กลับมา
    st, _ = label_api.handle('DELETE', ['labels', 'DEMO', lid], None, user); assert st == 200
    log = (config.LABELS_DIR / 'DEMO.log.jsonl').read_text().strip().splitlines()
    assert json.loads(log[-1])['op'] == 'delete' and any(json.loads(l)['op'] == 'add' for l in log)
    assert all(i['id'] != lid for i in labels_store.read('DEMO'))
    retrain.run(log=quiet)
    back = json.loads((config.PRED_DIR / 'DEMO.json').read_text())['classifier']
    assert back['metrics']['macroF1'] > .85 and back['regression'] is False, back
    # 5b) ข้อมูลใหม่ + ชนิดความเสียหายใหม่ที่โมเดลไม่เคยเห็น (DV-D = Looseness): โมเดลทายผิดก่อน -> ผู้เชี่ยวชาญ label -> เทรนใหม่ ทายถูก
    truth2 = demo_data.make('DEMO', looseness=True)
    kd = [k for k in truth2 if k.startswith('DV-D|')]; td = sorted(k.split('|')[1] for k in kd)
    retrain.run(log=quiet)
    p2 = json.loads((config.PRED_DIR / 'DEMO.json').read_text())
    assert all(k in p2['captures'] for k in kd) and sum(p2['captures'][k]['label'] == 'Looseness' for k in kd) == 0, 'โมเดลต้องยังไม่รู้จัก Looseness'
    st, body = label_api.handle('POST', ['labels', 'DEMO'], {'dv': 'DV-D', 'from': td[0], 'to': td[-1], 'cls': 'หลวม', 'evidence': 'confirmed'}, user)
    assert st == 200 and body['item']['cls'] == 'Looseness', body
    retrain.run(log=quiet)
    p3 = json.loads((config.PRED_DIR / 'DEMO.json').read_text())
    assert 'Looseness' in p3['classifier']['classes']
    hit = sum(p3['captures'][k]['label'] == 'Looseness' for k in kd) / len(kd); assert hit > .9, hit
    m2 = p3['classifier']
    # 6) สิทธิ์: ผู้ชม/บริษัทอื่นเขียนหรืออ่านไม่ได้ ; ข้อมูลผิดรูปแบบถูกปฏิเสธ
    assert label_api.handle('POST', ['labels', 'DEMO'], {'dv': 'x'}, {**user, 'can_label': False})[0] == 403
    assert label_api.handle('GET', ['labels', 'DEMO'], None, {**user, 'company': 'OTHER'})[0] == 403
    assert label_api.handle('GET', ['labels', '../x'], None, {**user, 'platform': True})[0] == 400
    assert label_api.handle('POST', ['labels', 'DEMO'], {'dv': 'a', 'from': '2026-02-01T10:00', 'to': '2026-01-01T10:00', 'cls': 'x'}, user)[0] == 400
    assert label_api.handle('POST', ['labels', 'DEMO'], {'dv': 'a', 'from': '2026-01-01T10:00', 'cls': '  '}, user)[0] == 400
    # 7) โมเดลโลดเองผ่าน manifest: วางไฟล์ joblib + manifest.json แล้ว adapter โหลดได้ ; ฟีเจอร์ที่ไม่รู้จัก = ปฏิเสธชัดเจน
    import joblib
    from sklearn.dummy import DummyClassifier
    mid, d = registry.new_dir('classifier')
    X = np.nan_to_num(collect.features('DEMO')['X']); y = np.array(['a'] * (len(X) // 2) + ['b'] * (len(X) - len(X) // 2))
    joblib.dump(DummyClassifier(strategy='prior').fit(X[:, :3], y), d / 'm.joblib')
    mm = {'id': mid, 'role': 'classifier', 'kind': 'sklearn', 'file': 'm.joblib', 'features': F.FEATURES[:3], 'classes': ['a', 'b'], 'feature_version': F.FEATURE_VERSION}
    out = adapters.load(mm).predict(collect.features('DEMO')['X'][:2]); assert out[0]['label'] in 'ab'
    try: adapters.load({**mm, 'features': ['ch1_rms_mm_s_rms']}).predict(X[:2]); assert False
    except ValueError as e: assert 'ฟีเจอร์' in str(e)
    print('ผ่านทั้งหมด · macro-F1 =', m['metrics']['macroF1'], '· ถูก', round(right, 3), '· คลาส', m2['classes'])

if __name__ == '__main__':
    test_all()
