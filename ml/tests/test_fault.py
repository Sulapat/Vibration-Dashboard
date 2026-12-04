"""ทดสอบตัวแยกชนิดความเสียหาย (role 'fault'): python ml/tests/test_fault.py (หรือ pytest) -- ใช้โฟลเดอร์ชั่วคราว ไม่แตะข้อมูลจริง
ตรวจ: ฟีเจอร์ความเสียหายให้ค่าตรงลายเซ็น -> label ระดับความรุนแรงไม่ปนกับชนิดความเสียหาย -> เทรน/ทำนาย role 'fault' -> เสียบโมเดลภายนอกผ่าน manifest -> ข้อมูลไม่ครบไม่พัง"""
import json, os, sys, tempfile
from pathlib import Path
tmp = Path(tempfile.mkdtemp(prefix='vgfault_'))
os.environ.update(VG_ROOT=str(tmp), VG_DATA=str(tmp / 'data'), VG_MODELS=str(tmp / 'models'), VG_CLASSIFIER_SCOPE='global', VG_ANOMALY_SCOPE='company')
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
from ml import adapters, collect, config, demo_data, fault_features as FF, features as F, label_api, registry, retrain
from ml.classes import canonical, kind_of

quiet = lambda *a: None


def col(v, name):
    return float(v[FF.FEATURES.index(name)])


def test_features():
    rng = np.random.RandomState(1)
    ctx = FF.context({'runningSpeed': demo_data.RPM, 'bearingList': [demo_data.BEARING]}, demo_data.RPM)
    assert len(ctx['bearings']) == 1 and abs(ctx['bearings'][0]['bpfo'] - 3.58 * 25) < 1e-6      # order -> Hz
    ex = lambda kind: FF.extract({'p': demo_data.spectrum(kind, rng).tolist()}, demo_data.FS, ctx)
    normal, outer, inner, elec, mis = (ex(k) for k in ('Normal', 'Bearing - Outer race', 'Bearing - Inner race', 'Electrical', 'Misalignment'))
    assert col(outer, 'x_bpfo_prom') > col(normal, 'x_bpfo_prom') + .3
    assert col(inner, 'x_bpfi_prom') > col(normal, 'x_bpfi_prom') + .3 and col(inner, 'x_bpfi_sb') > col(normal, 'x_bpfi_sb') + .2
    assert col(elec, 'x_line2x') > col(normal, 'x_line2x') + .3
    assert col(mis, 'ax_2x') > col(normal, 'ax_2x') + .3                                          # 2X เด่นในแนวแกน
    # ข้อมูลไม่ครบ (ไม่รู้ RPM/ไม่มีตลับลูกปืน/ไม่มีสเปกตรัม) = NaN ไม่ใช่ error
    bare = FF.extract({'p': demo_data.spectrum('Normal', rng).tolist()}, demo_data.FS, FF.context(None, None))
    assert len(bare) == len(FF.FEATURES) and np.isnan(col(bare, 'x_bpfo_e')) and np.isnan(col(bare, 'x_harm10')) and np.isfinite(col(bare, 'x_line2x'))
    assert np.isnan(FF.extract({}, demo_data.FS, ctx)[:-3]).all()                  # capture ไม่มีสเปกตรัม -> ฟีเจอร์ทั้งหมดเป็น NaN
    # bearingList ในหน่วย Hz (ค่า >= 30) ใช้ได้เหมือนกัน ไม่ต้องคูณ RPM
    hz = FF.bearings_of({'bearingList': [{'name': 'b', 'bpfo': 89.5, 'bpfi': 135.5}]}, None)
    assert hz and abs(hz[0]['bpfo'] - 89.5) < 1e-9


def test_kinds():
    assert kind_of('ปกติ') == 'normal' and kind_of('SATISFACTORY') == 'severity' and kind_of(' unacceptable ') == 'severity' and kind_of('Zone C') == 'severity'
    assert kind_of('หลวม') == 'fault' and kind_of('Gear mesh') == 'fault' and kind_of('  ') == ''
    assert canonical('zone d') == 'UNACCEPTABLE'


def test_pipeline():
    truth = demo_data.make('DEMO', inner=True)
    keys = list(truth)
    user = {'name': 'expert1', 'company': 'DEMO', 'platform': False, 'can_label': True}
    by, dvs = {}, {}
    for k, f in truth.items():
        dv, t = k.split('|'); by.setdefault((dv, f), []).append(t); dvs.setdefault(dv, []).append(t)
    # 1) label ระดับความรุนแรง (แบบที่ข้อมูลจริงมี) ทั้งช่วงของเซนเซอร์ -> เทรนเฉพาะ classifier ; ยังไม่มีโมเดล fault
    sev = {'Normal': 'Normal', 'Unbalance': 'SATISFACTORY', 'Misalignment': 'unsatisfactory', 'Bearing - Outer race': 'UNACCEPTABLE', 'Bearing - Inner race': 'zone d', 'Electrical': 'SATISFACTORY'}
    for (dv, f), ts in by.items():
        ts.sort(); st, b = label_api.handle('POST', ['labels', 'DEMO'], {'dv': dv, 'from': ts[0], 'to': ts[-1], 'cls': sev[f]}, user); assert st == 200, b
    r = retrain.run(log=quiet)
    assert 'supervised:global' in r['did'] and not any(x.startswith('fault') for x in r['did']), r
    pred = json.loads((config.PRED_DIR / 'DEMO.json').read_text())
    assert pred['fault'] is None and set(pred['classifier']['classes']) == {'UNACCEPTABLE', 'SATISFACTORY', 'UNSATISFACTORY', 'Normal'}, pred['classifier']['classes']
    assert all('fault' not in v for v in pred['captures'].values()) and pred['faultPending'] == 0
    # 2) ผู้เชี่ยวชาญใส่ label ชนิดความเสียหาย (ทับช่วงเวลาเดียวกับ label ความรุนแรง) -> เทรน fault ; classifier ไม่ปน
    for (dv, f), ts in by.items():
        ts.sort(); st, b = label_api.handle('POST', ['labels', 'DEMO'], {'dv': dv, 'from': ts[0], 'to': ts[-1], 'cls': f, 'evidence': 'confirmed' if f != 'Normal' else 'signal'}, user); assert st == 200, b
    r = retrain.run(log=quiet)
    assert 'fault:global' in r['did'], r
    pred = json.loads((config.PRED_DIR / 'DEMO.json').read_text())
    fm, cm = pred['fault'], pred['classifier']
    want = set(demo_data.FAULTS) | set(demo_data.EXTRA_FAULTS)
    assert fm and set(fm['classes']) == want, fm['classes']
    assert set(cm['classes']) == {'UNACCEPTABLE', 'SATISFACTORY', 'UNSATISFACTORY', 'Normal'}, 'classifier ต้องไม่เรียนชนิดความเสียหาย'
    assert fm['metrics']['macroF1'] > .85, fm['metrics']
    assert fm['topFeatures'] and all(n in F.FEATURES + FF.FEATURES for n, _ in fm['topFeatures'])
    right = sum(pred['captures'][k]['fault']['label'] == truth[k] for k in keys) / len(keys)
    assert right > .9, right
    f0 = pred['captures'][keys[0]]['fault']
    assert set(f0) >= {'label', 'p', 'top', 'uncertain'} and 'label' in pred['captures'][keys[0]]      # ผล classifier เดิมยังอยู่ ไม่ถูกทับ
    assert pred['captures'][keys[0]]['label'] in cm['classes']
    assert pred['pending'] == 0 and pred['faultPending'] == 0
    before = cm['id']
    # 3) รอบที่สองไม่เปลี่ยนอะไร -> ไม่เทรนซ้ำ ; แคชฟีเจอร์ความเสียหายถูกใช้
    assert retrain.run(log=quiet)['did'] == []
    assert (config.FEAT_DIR / 'DEMO.fault.npz').exists()
    # 4) label ใหม่ชนิดความเสียหายทำให้ faultPending ขึ้น แต่ไม่แตะ pending ของ classifier
    import time; time.sleep(1.1)                                  # เวลา label/โมเดลละเอียดระดับวินาที -- ต้องใหม่กว่าเวลาเทรนจริง ๆ
    ts = sorted(by[('DV-A', 'Normal')]); label_api.handle('POST', ['labels', 'DEMO'], {'dv': 'DV-A', 'from': ts[0], 'to': ts[0], 'cls': 'Looseness'}, user)
    from ml import predict; predict.run(['DEMO'], log=quiet)
    p2 = json.loads((config.PRED_DIR / 'DEMO.json').read_text())
    assert p2['faultPending'] == 1 and p2['pending'] == 0, (p2['faultPending'], p2['pending'])
    r = retrain.run(log=quiet)                                                  # label ชนิดความเสียหายล้วน ๆ -> เทรนเฉพาะ fault ไม่แตะ classifier ระดับความรุนแรง
    assert 'fault:global' in r['did'] and 'supervised:global' not in r['did'], r
    assert registry.active()['classifier']['global'] == before


def test_external_model():
    """โมเดลที่เทรนข้างนอก (role 'fault') วางตาม manifest -> ใช้ได้ ; ฟีเจอร์ความเสียหายที่ไม่มีในโค้ด/เวอร์ชันไม่ตรง = ปฏิเสธชัดเจน"""
    import joblib
    from sklearn.dummy import DummyClassifier
    truth = demo_data.make('EXT', inner=True)
    feat = collect.features('EXT'); ffx = collect.fault_features('EXT'); X = np.hstack([feat['X'], ffx])
    names = ['x_bpfo_prom', 'x_bpfi_prom', 'x_log_rms']
    mid, d = registry.new_dir('fault')
    joblib.dump(DummyClassifier(strategy='prior').fit(np.nan_to_num(X[:, :3]), np.array(['Normal'] * (len(X) // 2) + ['Unbalance'] * (len(X) - len(X) // 2))), d / 'm.joblib')
    mm = {'id': mid, 'role': 'fault', 'kind': 'sklearn', 'file': 'm.joblib', 'features': ['x_log_rms', 'x_bpfo_e', 'x_bpfi_e'], 'classes': ['Normal', 'Unbalance'],
          'feature_version': F.FEATURE_VERSION, 'fault_feature_version': config.FAULT_FEATURE_VERSION, 'trainedAt': registry.now(), 'scope': 'global'}
    out = adapters.load(mm).predict(X[:2]); assert out[0]['label'] in ('Normal', 'Unbalance')            # เลือกคอลัมน์จากชุดรวม (ทั่วไป + ความเสียหาย)
    try: adapters.load({**mm, 'fault_feature_version': 999}); assert False
    except ValueError as e: assert 'ฟีเจอร์ความเสียหาย' in str(e)
    try: adapters.load({**mm, 'features': ['x_no_such_feature']}).predict(X[:2]); assert False
    except ValueError as e: assert 'ฟีเจอร์' in str(e)
    registry.write_manifest(d, mm); registry.promote('fault', 'global', mid)
    assert registry.active_for('fault', 'EXT')['id'] == mid
    from ml import predict; predict.run(['EXT'], log=quiet)
    doc = json.loads((config.PRED_DIR / 'EXT.json').read_text())
    assert doc['fault']['id'] == mid and len(doc['captures']) == len(truth) and all('fault' in v for v in doc['captures'].values())


if __name__ == '__main__':
    test_features(); test_kinds(); test_pipeline(); test_external_model()
    print('ผ่านทั้งหมด (fault)')
