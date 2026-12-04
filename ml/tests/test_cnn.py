"""ทดสอบ CNN (Tuning + Window-Based) ทั้งเส้น: python ml/tests/test_cnn.py  -- ใช้ข้อมูลจำลองในโฟลเดอร์ชั่วคราว ไม่แตะข้อมูลจริง ต้องมี tensorflow
ตรวจ: window_index/stack ถูกต้อง -> เทรน+tuning -> manifest/คลัง -> predict เขียน data/pred ตามสัญญาที่ dashboard อ่าน -> ผลทำนายตรงกับเฉลย"""
import json, os, sys, tempfile
from pathlib import Path
tmp = Path(tempfile.mkdtemp(prefix='vgcnn_'))
os.environ.update(VG_ROOT=str(tmp), VG_DATA=str(tmp / 'data'), VG_MODELS=str(tmp / 'models'), VG_CLASSIFIER_SCOPE='global', VG_ANOMALY_SCOPE='company', VG_SPLIT_LABELS='0', VG_FAULT_MODEL='0')   # โหมดเดิม: classifier เรียนทุก label (ชนิดใหม่ทดสอบใน test_fault.py)
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
from ml import collect, config, demo_data, label_api, predict, registry, train_cnn, windows


def test_windows():
    dvs = ['a', 'b', 'a', 'a', 'b']; ts = ['2026-01-03', '2026-01-01', '2026-01-01', '2026-01-02', '2026-01-02']   # ลำดับในไฟล์ไม่เรียงเวลา
    idx = windows.window_index(dvs, ts, 3)
    assert idx[0].tolist() == [2, 3, 0]          # a: 01-01(2) 01-02(3) 01-03(0)
    assert idx[2].tolist() == [2, 2, 2]          # capture แรกของ a: เติมซ้ำด้านซ้าย
    assert idx[4].tolist() == [1, 1, 4]          # b: 01-01(1) 01-02(4)
    Z = np.arange(5 * 256 * 3, dtype=np.float32).reshape(5, 256, 3)
    s = windows.stack(Z, idx)
    assert s.shape == (5, 256, 9) and np.array_equal(s[0, :, 3:6], Z[3]) and np.array_equal(s[0, :, 6:9], Z[0])


def test_cnn_end_to_end():
    truth = demo_data.make('DEMO')
    user = {'name': 'expert1', 'company': 'DEMO', 'platform': False, 'can_label': True}
    by = {}
    for k, f in truth.items(): by.setdefault((k.split('|')[0], f), []).append(k.split('|')[1])
    for (dv, f), ts in by.items():
        ts.sort()
        # แบ่งแต่ละช่วงเป็นหลาย episode (ช่วงละ ~ครึ่ง) เพื่อให้แบ่ง train/val/test ตาม episode ได้
        h = len(ts) // 2
        for a, b in ((ts[0], ts[h - 1]), (ts[h], ts[-1])):
            st, body = label_api.handle('POST', ['labels', 'DEMO'], {'dv': dv, 'from': a, 'to': b, 'cls': f, 'evidence': 'signal'}, user)
            assert st == 200, body
    logs = []
    m = train_cnn.train('global', None, promote=True, log=logs.append, n_trials=3, max_epochs=15, seed=0)
    assert m, logs
    assert m['kind'] == 'keras-window' and m['window'] in config.CNN_WINDOWS and len(m['tuning']['trials']) == 3
    assert set(m['classes']) <= set(demo_data.FAULTS) and m['metrics']['macroF1'] >= 0
    assert registry.active()['classifier']['global'] == m['id'] or m['metrics']['macroF1'] < config.MIN_F1_TO_PROMOTE
    registry.promote('classifier', 'global', m['id'])             # บังคับใช้เพื่อทดสอบฝั่งทำนาย
    predict.run(['DEMO'], log=lambda *a: None)
    doc = json.loads((config.PRED_DIR / 'DEMO.json').read_text())
    assert doc['classifier']['id'] == m['id'] and doc['classifier']['metrics']['macroF1'] == m['metrics']['macroF1']
    caps = doc['captures']
    assert len(caps) == len(truth)
    one = next(iter(caps.values()))
    assert {'label', 'p', 'top', 'uncertain'} <= set(one) and 0 <= one['p'] <= 1
    right = sum(caps[k]['label'] == truth[k] for k in truth) / len(truth)
    print('window =', m['window'], '| test macro-F1 =', m['metrics']['macroF1'], '| accuracy ทั้งชุด =', round(right, 3))
    assert right > .8, right


if __name__ == '__main__':
    test_windows(); print('windows OK')
    test_cnn_end_to_end(); print('cnn end-to-end OK')
