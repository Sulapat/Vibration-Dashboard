"""สร้างฟีเจอร์จาก 1 capture ของ Vib-Guard (RMS/peak/kurtosis/velocity 3 แกน + สเปกตรัม 256 bin ต่อแกน)
ฟีเจอร์ทุกตัวเป็นอัตราส่วน/ลอการิทึม เพื่อให้เทียบข้ามเครื่องได้ ; ค่าที่คำนวณไม่ได้ (เช่น ไม่รู้ RPM) = NaN แล้วโมเดลเติมค่ากลางเอง
เปลี่ยนนิยามฟีเจอร์ = ต้องเพิ่ม FEATURE_VERSION (แคชและโมเดลเก่าจะถูกสร้าง/ตรวจใหม่ ไม่ปนกัน)"""
import numpy as np

FEATURE_VERSION = 1
AXES = ('x', 'y', 'z')                                   # ตรงกับ NM = X (Vertical), Y (Axial), Z (Horizontal)
BANDS = [(0, .02), (.02, .05), (.05, .1), (.1, .2), (.2, .4), (.4, 1.0)]   # สัดส่วนของ Nyquist
PER_AXIS = (['log_rms', 'log_peak', 'crest', 'kurt', 'log_vel', 'centroid', 'spread', 'flatness', 'spec_kurt', 'peak_pos', 'log_peak_ratio']
            + [f'band{i}' for i in range(len(BANDS))]
            + ['e1x', 'r2x_1x', 'r3x_1x', 'subsync', 'harm_energy'])     # 5 ตัวท้ายต้องรู้ RPM + sample rate
CROSS = ['ax_y_vs_xz', 'ax_x_vs_z']
FEATURES = [f'{a}_{n}' for a in AXES for n in PER_AXIS] + CROSS
_EPS = 1e-12


def _num(v):
    try:
        v = float(v)
        return v if np.isfinite(v) else np.nan
    except (TypeError, ValueError):
        return np.nan


def _log10(v):
    return float(np.log10(v)) if np.isfinite(v) and v > 0 else np.nan


def _axis(rms, peak, kurt, vel, p, fs, rpm):
    o = dict.fromkeys(PER_AXIS, np.nan)
    o['log_rms'], o['log_peak'], o['log_vel'] = _log10(rms), _log10(peak), _log10(vel)
    o['kurt'] = kurt
    if np.isfinite(rms) and rms > 0 and np.isfinite(peak):
        o['crest'] = peak / rms
    if p is None:
        return o
    p = np.clip(np.nan_to_num(np.asarray(p, float), nan=0.0), 0, None)
    n = len(p); pw = p * p; tot = pw.sum()
    if n < 16 or tot <= 0:
        return o
    k = (np.arange(n) + .5) / n                          # ความถี่เป็นสัดส่วนของ Nyquist
    cen = float((k * pw).sum() / tot)
    o['centroid'] = cen
    o['spread'] = float(np.sqrt(((k - cen) ** 2 * pw).sum() / tot))
    o['flatness'] = float(np.exp(np.log(p + _EPS).mean()) / (p.mean() + _EPS))
    sd = p.std()
    o['spec_kurt'] = float(((p - p.mean()) ** 4).mean() / sd ** 4) if sd > 0 else np.nan
    o['peak_pos'] = float(k[int(p.argmax())])
    o['log_peak_ratio'] = _log10(p.max() / (p.mean() + _EPS))
    for i, (lo, hi) in enumerate(BANDS):
        o[f'band{i}'] = float(pw[(k >= lo) & (k < hi)].sum() / tot)
    if fs and rpm and rpm > 0:
        nyq, f1 = fs / 2.0, rpm / 60.0
        df = nyq / n
        if 3 * df < f1 < nyq * .9:
            def amp(m):                                  # แอมพลิจูดสูงสุดรอบ m×1X (±1 bin)
                f = m * f1
                if f >= nyq - df:
                    return np.nan
                i = int(round(f / df - .5))
                return float(p[max(0, i - 1):i + 2].max())
            a = [amp(m) for m in range(1, 6)]
            if np.isfinite(a[0]):
                o['e1x'] = a[0] ** 2 / tot
                if a[0] > 0:
                    o['r2x_1x'] = min(a[1] / a[0], 20.0) if np.isfinite(a[1]) else np.nan
                    o['r3x_1x'] = min(a[2] / a[0], 20.0) if np.isfinite(a[2]) else np.nan
                m_ = (k * nyq >= .3 * f1) & (k * nyq <= .9 * f1)
                o['subsync'] = float(pw[m_].sum() / tot)
                o['harm_energy'] = float(min(1.0, sum(x * x for x in a if np.isfinite(x)) / tot))
    return o


def extract(rec, fs=None, rpm=None):
    """rec = หนึ่งรายการใน data/<บริษัท>.json -> np.ndarray ยาว len(FEATURES)"""
    def arr(name):
        v = rec.get(name)
        return [_num(x) for x in v] if isinstance(v, (list, tuple)) else []
    rms, peak, kurt, vel = arr('rms'), arr('peak'), arr('kurt'), arr('vel')
    spec = rec.get('p') if isinstance(rec.get('p'), (list, tuple)) else []
    out = []
    for a in range(3):
        g = lambda l: l[a] if a < len(l) else np.nan
        p = spec[a] if a < len(spec) and isinstance(spec[a], (list, tuple)) else None
        o = _axis(g(rms), g(peak), g(kurt), g(vel), p, _num(fs), _num(rpm))
        out += [o[n] for n in PER_AXIS]
    rx, ry, rz = (rms + [np.nan] * 3)[:3]
    ya = _log10(ry / ((rx + rz) / 2)) if np.isfinite(ry) and np.isfinite(rx) and np.isfinite(rz) and rx + rz > 0 and ry > 0 else np.nan
    xz = _log10(rx / rz) if np.isfinite(rx) and np.isfinite(rz) and rx > 0 and rz > 0 else np.nan
    return np.array(out + [ya, xz], dtype=float)


def select(X, names, all_names=None):
    """เลือก/เรียงคอลัมน์ตามรายชื่อที่โมเดลต้องการ ; ชื่อที่ไม่มีในนิยามฟีเจอร์ปัจจุบัน = โมเดลนี้สร้างฟีเจอร์ด้วยโค้ดอื่น ใช้ไม่ได้
    all_names = ชื่อคอลัมน์ของ X (ค่าเริ่มต้น FEATURES ; role 'fault' ส่ง FEATURES + fault_features.FEATURES)"""
    idx = {n: i for i, n in enumerate(all_names or FEATURES)}
    miss = [n for n in names if n not in idx]
    if miss:
        raise ValueError(f'โมเดลต้องการฟีเจอร์ที่ ml/features.py ไม่มี ({len(miss)} ตัว เช่น {miss[:3]}) -- ต้องเพิ่มโค้ดสร้างฟีเจอร์นั้นก่อน')
    return X[:, [idx[n] for n in names]]
