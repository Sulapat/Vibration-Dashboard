"""ตัวโหลดไฟล์โมเดลตาม manifest.kind -- เพิ่มชนิดโมเดลใหม่โดยไม่ต้องแก้ dashboard/pipeline: เขียนคลาสแล้ว register('ชื่อ kind', คลาส)
Classifier adapter: .predict(X) -> list ของ {'label', 'p', 'top': [[คลาส, ความน่าจะเป็น], ...]}
  role 'fault' (ตัวแยกชนิดความเสียหาย) ใช้ adapter ชุดเดียวกัน (sklearn/onnx/keras/keras-window) ต่างกันที่ X = ฟีเจอร์ทั่วไป + ฟีเจอร์ความเสียหาย (fault_features)
  manifest['features'] อ้างชื่อจากทั้งสองชุดได้ ; manifest['fault_feature_version'] ต้องตรงกับ config.FAULT_FEATURE_VERSION
Anomaly adapter   : .predict(X, dvs) -> list ของ {'score', 'flag', 'cluster', 'dev'}
X = ฟีเจอร์ตามลำดับ FEATURES ปัจจุบัน; adapter เลือกคอลัมน์ตาม manifest['features'] เอง (ถ้าไม่ระบุ = ใช้ทั้งหมด)"""
import json
import numpy as np
from ml import config, features as F, fault_features as FF

ADAPTERS = {}


def register(kind):
    def deco(cls):
        ADAPTERS[kind] = cls
        return cls
    return deco


def load(manifest):
    d = config.MODELS / manifest['id']
    if manifest.get('feature_version', F.FEATURE_VERSION) != F.FEATURE_VERSION:
        raise ValueError(f"โมเดล {manifest['id']} ใช้ฟีเจอร์เวอร์ชัน {manifest.get('feature_version')} แต่โค้ดปัจจุบันเป็น {F.FEATURE_VERSION} -- เทรนใหม่")
    if manifest.get('role') == 'fault' and manifest.get('fault_feature_version', config.FAULT_FEATURE_VERSION) != config.FAULT_FEATURE_VERSION:
        raise ValueError(f"โมเดล {manifest['id']} ใช้ฟีเจอร์ความเสียหายเวอร์ชัน {manifest.get('fault_feature_version')} แต่โค้ดปัจจุบันเป็น {config.FAULT_FEATURE_VERSION} -- เทรนใหม่")
    if manifest['kind'] not in ADAPTERS:
        raise ValueError(f"ไม่รู้จักชนิดโมเดล '{manifest['kind']}' (มี: {', '.join(ADAPTERS)})")
    return ADAPTERS[manifest['kind']](manifest, d)


def _top(probs, classes, abstain):
    out = []
    for row in probs:
        order = np.argsort(row)[::-1][:3]
        top = [[str(classes[i]), round(float(row[i]), 3)] for i in order]
        out.append({'label': top[0][0], 'p': top[0][1], 'top': top, 'uncertain': bool(top[0][1] < abstain)})
    return out


class _Base:
    def __init__(self, m, d):
        self.m, self.dir = m, d
        self.cols = m.get('features')
        self.names = F.FEATURES + FF.FEATURES if m.get('role') == 'fault' else F.FEATURES   # ชื่อคอลัมน์ของ X ที่ predict.py ส่งมา

    def X(self, X):
        return F.select(X, self.cols, self.names) if self.cols else X


@register('sklearn')
class SklearnClassifier(_Base):
    """ไฟล์ joblib ของ estimator/Pipeline ใดก็ได้ที่มี predict_proba (แนะนำให้รวม imputer/scaler ไว้ใน Pipeline เดียวกัน)"""
    def __init__(self, m, d):
        super().__init__(m, d)
        import joblib
        self.model = joblib.load(d / m['file'])
        self.classes = list(m.get('classes') or getattr(self.model, 'classes_', []))

    def predict(self, X, dvs=None):
        return _top(self.model.predict_proba(self.X(X)), self.classes, self.m.get('abstain_p', config.ABSTAIN_P))


@register('onnx')
class OnnxClassifier(_Base):
    """ONNX (ส่งออกจาก sklearn/PyTorch/Keras ได้) -- ต้องมี onnxruntime ; อินพุต float32 [n, ฟีเจอร์] ; เอาต์พุตตัวแรกหรือตัวที่ชื่อมี 'prob' เป็นความน่าจะเป็น
    ค่า NaN ถูกแทนด้วย m['fill'] (ค่ากลางตอนเทรน, list ตามลำดับฟีเจอร์) หรือ 0"""
    def __init__(self, m, d):
        super().__init__(m, d)
        import onnxruntime as ort
        self.sess = ort.InferenceSession(str(d / m['file']), providers=['CPUExecutionProvider'])
        self.classes = list(m['classes'])

    def predict(self, X, dvs=None):
        X = self.X(X).astype(np.float32)
        fill = np.array(self.m.get('fill') or [0.0] * X.shape[1], dtype=np.float32)
        X = np.where(np.isnan(X), fill, X)
        outs = self.sess.run(None, {self.sess.get_inputs()[0].name: X})
        names = [o.name for o in self.sess.get_outputs()]
        i = next((k for k, n in enumerate(names) if 'prob' in n.lower()), 0 if len(outs) == 1 else 1)
        P = outs[i]
        if isinstance(P, list):                                   # sklearn-onnx zipmap: list ของ dict
            P = np.array([[row[c] for c in self.classes] for row in P])
        return _top(np.asarray(P), self.classes, self.m.get('abstain_p', config.ABSTAIN_P))


@register('keras')
class KerasClassifier(_Base):
    """Keras (.keras/.h5) -- ต้องมี tensorflow ; manifest['scaler'] = ไฟล์ joblib ของ scaler (ถ้ามี) ; manifest['input'] = 'tabular' หรือ 'sequence'
    'sequence' = reshape เป็น [n, ฟีเจอร์, 1] (แบบ Conv1D ที่เทรนจากเวกเตอร์ฟีเจอร์)"""
    def __init__(self, m, d):
        super().__init__(m, d)
        import joblib
        from tensorflow import keras
        self.model = keras.models.load_model(d / m['file'])
        self.scaler = joblib.load(d / m['scaler']) if m.get('scaler') else None
        self.classes = list(m['classes'])

    def predict(self, X, dvs=None):
        X = self.X(X)
        fill = np.array(self.m.get('fill') or [0.0] * X.shape[1])
        X = np.where(np.isnan(X), fill, X)
        if self.scaler is not None:
            X = self.scaler.transform(X)
        if self.m.get('input') == 'sequence':
            X = X[..., None]
        return _top(np.asarray(self.model.predict(X, verbose=0)), self.classes, self.m.get('abstain_p', config.ABSTAIN_P))


@register('keras-window')
class KerasWindowClassifier(_Base):
    """CNN แบบ window-based จาก ml/train_cnn.py : อินพุต = สเปกตรัม log 3 แกน × 256 bin ของ capture ล่าสุด W ครั้งของเซนเซอร์เดียวกัน
    manifest: window (W), norm {mean,std ราย 3 แกน}, nb ; ต้องมี tensorflow ; predict.py ส่ง records/ts เข้ามาให้ (needs_records)"""
    needs_records = True

    def __init__(self, m, d):
        super().__init__(m, d)
        from tensorflow import keras
        self.model = keras.models.load_model(d / m['file'], compile=False)
        self.classes = list(m['classes'])

    def predict(self, X, dvs=None, records=None, ts=None):
        if records is None or ts is None or dvs is None:
            raise ValueError('โมเดล keras-window ต้องการ records + ts + dvs (เรียกผ่าน ml.predict)')
        from ml import windows
        nb = int(self.m.get('nb', windows.NB))
        P, ok = windows.log_spectra(records, nb)
        idx = windows.window_index(dvs, ts, int(self.m['window']))
        Xw = windows.stack(windows.normalise(P, self.m['norm']), idx)
        out = _top(np.asarray(self.model.predict(Xw, batch_size=256, verbose=0)), self.classes, self.m.get('abstain_p', config.ABSTAIN_P))
        return [r if ok[i] else {} for i, r in enumerate(out)]        # capture ที่ไม่มีสเปกตรัม = ไม่ทำนาย (ไม่เดา)


@register('anomaly-bundle')
class AnomalyBundle(_Base):
    """โมเดล unsupervised ที่ train_unsupervised.py สร้าง: IsolationForest + KMeans + baseline ราย dv"""
    def __init__(self, m, d):
        super().__init__(m, d)
        import joblib
        self.b = joblib.load(d / m['file'])

    def predict(self, X, dvs=None):
        b = self.b
        Z = b['pre'].transform(self.X(X))
        Z = np.clip(Z, -8, 8)
        raw = -b['iforest'].score_samples(Z)                      # สูง = ผิดปกติ
        score = np.searchsorted(b['ref'], raw, side='right') / len(b['ref'])   # เปอร์เซนไทล์เทียบข้อมูลตอนเทรน 0..1
        cl = b['kmeans'].predict(b['pca'].transform(Z)) if b.get('kmeans') is not None else [None] * len(Z)
        out = []
        for i, z in enumerate(Z):
            dev = ratio = None
            st = b['dv'].get(dvs[i]) if dvs is not None else None
            if st is not None:
                dev = float(np.sqrt(np.mean((z - st['med']) ** 2)))
                ratio = round(dev / max(st['dev_med'], 1e-6), 2)
            out.append({'score': round(float(score[i]), 3), 'flag': bool(score[i] >= self.m['threshold']),
                        'cluster': None if cl[i] is None else int(cl[i]), 'dev': ratio})
        return out
